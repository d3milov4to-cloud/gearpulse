"""
GearPulse Automation Orchestrator
Master script that coordinates scraping, content generation, and publishing
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List
import os
import sys

from scrapers.base import get_db_session, init_database
from scrapers.bhphoto import BHPhotoScraper, scrape_all_categories
from scrapers.deal_detector import DealDetector, DealNotifier
from content.generator import ContentGenerator
from content.wordpress_publisher import WordPressPublisher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/var/log/gearpulse/automation.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class GearPulseOrchestrator:
    """Main automation orchestrator"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.db_session = get_db_session(config['database_url'])
        
        # Initialize components
        self.content_generator = ContentGenerator(
            self.db_session,
            config['openai_api_key']
        )
        
        self.wordpress_publisher = WordPressPublisher({
            'wordpress_url': config['wordpress_url'],
            'wordpress_username': config['wordpress_username'],
            'wordpress_app_password': config['wordpress_app_password']
        })
        
        self.deal_detector = DealDetector(self.db_session)
        self.deal_notifier = DealNotifier(config)
    
    async def run_daily_automation(self):
        """
        Full daily automation workflow
        
        Executed once per day at 2 AM via cron:
        0 2 * * * cd /root/gearpulse-automation && python3 orchestrator.py --mode daily
        """
        logger.info("="*60)
        logger.info("Starting Daily Automation Workflow")
        logger.info("="*60)
        
        try:
            # Step 1: Run all scrapers (takes 2-3 hours)
            logger.info("Step 1: Scraping product data from all retailers")
            await self._run_scrapers()
            
            # Step 2: Detect deals
            logger.info("Step 2: Detecting new deals")
            deals = await self._detect_and_publish_deals()
            
            # Step 3: Generate new comparison articles
            logger.info("Step 3: Generating new comparison content")
            await self._generate_new_content()
            
            # Step 4: Update existing price tables
            logger.info("Step 4: Updating price tables in existing posts")
            await self._update_price_tables()
            
            # Step 5: Generate VS articles
            logger.info("Step 5: Creating head-to-head comparisons")
            await self._generate_vs_articles()
            
            logger.info("="*60)
            logger.info("Daily Automation Complete!")
            logger.info(f"Deals found: {len(deals)}")
            logger.info("="*60)
            
        except Exception as e:
            logger.error(f"Daily automation failed: {str(e)}", exc_info=True)
            # Send alert email to admin
            await self._send_admin_alert("Daily Automation Failed", str(e))
    
    async def run_hourly_deal_check(self):
        """
        Quick deal detection (runs every hour)
        
        Cron: 0 * * * * cd /root/gearpulse-automation && python3 orchestrator.py --mode deals
        """
        logger.info("Running hourly deal check...")
        
        try:
            deals = self.deal_detector.detect_deals(lookback_hours=2)
            
            if deals:
                logger.info(f"Found {len(deals)} new deals")
                
                # Publish top deals
                for deal in deals[:5]:  # Top 5 deals only
                    await self._publish_deal_alert(deal)
                
            else:
                logger.info("No new deals found")
                
        except Exception as e:
            logger.error(f"Deal check failed: {str(e)}", exc_info=True)
    
    async def run_6hour_scrape(self):
        """
        Quick price update scrape (every 6 hours)
        
        Cron: 0 */6 * * * cd /root/gearpulse-automation && python3 orchestrator.py --mode scrape
        """
        logger.info("Running 6-hour price update scrape...")
        
        try:
            # Only scrape high-priority products (top traffic pages)
            priority_products = await self._get_priority_products()
            
            scraper = BHPhotoScraper(self.db_session, self.config)
            await scraper.run_scraping_job(priority_products)
            
            logger.info(f"Scraped {len(priority_products)} priority products")
            
        except Exception as e:
            logger.error(f"6-hour scrape failed: {str(e)}", exc_info=True)
    
    async def _run_scrapers(self):
        """Run all configured scrapers"""
        # B&H Photo (primary)
        logger.info("Scraping B&H Photo...")
        await scrape_all_categories(self.db_session, self.config)
        
        # Add other retailers here as they're implemented
        # await scrape_adorama(self.db_session, self.config)
        # await scrape_amazon(self.db_session, self.config)
        
        logger.info("All scrapers completed")
    
    async def _detect_and_publish_deals(self) -> List:
        """Detect deals and publish deal alerts"""
        deals = self.deal_detector.detect_deals(lookback_hours=24)
        
        for deal in deals:
            await self._publish_deal_alert(deal)
        
        return deals
    
    async def _publish_deal_alert(self, deal):
        """Create and publish a deal alert post"""
        try:
            # Generate deal content
            content = await self.content_generator.generate_deal_alert_post(deal)
            
            # Publish to WordPress
            post_id = await self.wordpress_publisher.publish_post(
                content,
                status='publish'
            )
            
            if post_id:
                logger.info(f"Published deal alert: {deal.product_name}")
                
                # Send notifications
                await self.deal_notifier.send_deal_alert(deal)
            else:
                logger.error(f"Failed to publish deal alert: {deal.product_name}")
                
        except Exception as e:
            logger.error(f"Error publishing deal alert: {str(e)}", exc_info=True)
    
    async def _generate_new_content(self, num_articles: int = 10):
        """Generate new comparison articles"""
        from sqlalchemy import func
        from scrapers.base import Product
        
        # Find products without articles (or oldest articles)
        # For now, let's just get random products
        products = self.db_session.query(Product).order_by(
            func.random()
        ).limit(num_articles).all()
        
        for product in products:
            try:
                # Generate comparison article
                content = await self.content_generator.generate_comparison_article(
                    product.sku
                )
                
                # Publish
                post_id = await self.wordpress_publisher.publish_post(
                    content,
                    status='publish'
                )
                
                if post_id:
                    logger.info(f"Published new article: {product.name}")
                
                # Rate limiting
                await asyncio.sleep(5)
                
            except Exception as e:
                logger.error(f"Error generating content for {product.sku}: {str(e)}")
    
    async def _update_price_tables(self):
        """Update price comparison tables in existing posts"""
        # This would query for posts that need price updates
        # For now, update the 50 most trafficked posts
        
        logger.info("Price table updates would happen here")
        # Implementation would:
        # 1. Get list of top posts from analytics
        # 2. Extract product SKUs from each post
        # 3. Get current prices
        # 4. Update the price table HTML in the post
        # 5. Save back to WordPress
    
    async def _generate_vs_articles(self, num_articles: int = 5):
        """Generate head-to-head comparison articles"""
        from sqlalchemy import func
        from scrapers.base import Product
        
        # Find popular product pairs
        # For now, randomly select pairs from same category
        
        categories = self.db_session.query(Product.category).distinct().all()
        
        for (category,) in categories[:3]:  # Top 3 categories
            # Get top 2 products in this category
            products = self.db_session.query(Product).filter(
                Product.category == category
            ).limit(2).all()
            
            if len(products) == 2:
                try:
                    content = await self.content_generator.generate_vs_article(
                        products[0].sku,
                        products[1].sku
                    )
                    
                    post_id = await self.wordpress_publisher.publish_post(
                        content,
                        status='publish'
                    )
                    
                    if post_id:
                        logger.info(f"Published VS article: {products[0].name} vs {products[1].name}")
                    
                    await asyncio.sleep(5)
                    
                except Exception as e:
                    logger.error(f"Error generating VS article: {str(e)}")
    
    async def _get_priority_products(self) -> List[str]:
        """Get list of priority product URLs for quick scraping"""
        # This would integrate with Google Analytics to get top pages
        # For now, return empty list
        return []
    
    async def _send_admin_alert(self, subject: str, message: str):
        """Send alert email to admin"""
        logger.critical(f"ADMIN ALERT: {subject} - {message}")
        # Implementation would use SendGrid/AWS SES


async def run_weekly_maintenance():
    """
    Weekly maintenance tasks
    
    Cron: 0 3 * * 0 cd /root/gearpulse-automation && python3 orchestrator.py --mode weekly
    """
    logger.info("Running weekly maintenance...")
    
    # Clean up old price data (keep 90 days)
    # Regenerate sitemaps
    # Audit for broken links
    # Performance optimization
    # Backup database
    
    logger.info("Weekly maintenance complete")


async def generate_buying_guides():
    """
    Monthly buying guide generation
    
    Cron: 0 4 1 * * cd /root/gearpulse-automation && python3 orchestrator.py --mode guides
    """
    config = load_config()
    db_session = get_db_session(config['database_url'])
    
    generator = ContentGenerator(db_session, config['openai_api_key'])
    publisher = WordPressPublisher({
        'wordpress_url': config['wordpress_url'],
        'wordpress_username': config['wordpress_username'],
        'wordpress_app_password': config['wordpress_app_password']
    })
    
    # Generate guides for main categories
    categories = [
        'Mirrorless Cameras',
        'DSLR Cameras',
        'Camera Lenses',
        'Camera Tripods',
        'Camera Bags'
    ]
    
    for category in categories:
        try:
            logger.info(f"Generating buying guide for {category}...")
            
            content = await generator.generate_buying_guide(category)
            
            post_id = await publisher.publish_post(content, status='publish')
            
            if post_id:
                logger.info(f"Published buying guide: {category}")
            
            await asyncio.sleep(10)
            
        except Exception as e:
            logger.error(f"Error generating guide for {category}: {str(e)}")


def load_config() -> Dict[str, Any]:
    """Load configuration from environment variables"""
    return {
        'database_url': os.getenv('DATABASE_URL', 'postgresql://gearpulse:password@localhost/gearpulse'),
        'openai_api_key': os.getenv('OPENAI_API_KEY'),
        'scraperapi_key': os.getenv('SCRAPERAPI_KEY'),
        'wordpress_url': os.getenv('WORDPRESS_URL', 'https://gearpulse.io'),
        'wordpress_username': os.getenv('WORDPRESS_USERNAME'),
        'wordpress_app_password': os.getenv('WORDPRESS_APP_PASSWORD'),
        'bh_affiliate_id': os.getenv('BH_AFFILIATE_ID'),
        
        # Notification settings
        'email_enabled': os.getenv('EMAIL_ENABLED', 'false').lower() == 'true',
        'twitter_enabled': os.getenv('TWITTER_ENABLED', 'false').lower() == 'true',
        'reddit_enabled': os.getenv('REDDIT_ENABLED', 'false').lower() == 'true',
        
        # Scraping settings
        'delay_between_requests': int(os.getenv('DELAY_BETWEEN_REQUESTS', '2')),
        'concurrent_scrapers': int(os.getenv('CONCURRENT_SCRAPERS', '3')),
    }


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='GearPulse Automation Orchestrator')
    parser.add_argument(
        '--mode',
        choices=['daily', 'deals', 'scrape', 'weekly', 'guides', 'init'],
        required=True,
        help='Automation mode to run'
    )
    
    args = parser.parse_args()
    config = load_config()
    
    if args.mode == 'init':
        # Initialize database
        logger.info("Initializing database...")
        init_database(config['database_url'])
        logger.info("Database initialized successfully")
        return
    
    orchestrator = GearPulseOrchestrator(config)
    
    if args.mode == 'daily':
        asyncio.run(orchestrator.run_daily_automation())
    elif args.mode == 'deals':
        asyncio.run(orchestrator.run_hourly_deal_check())
    elif args.mode == 'scrape':
        asyncio.run(orchestrator.run_6hour_scrape())
    elif args.mode == 'weekly':
        asyncio.run(run_weekly_maintenance())
    elif args.mode == 'guides':
        asyncio.run(generate_buying_guides())


if __name__ == "__main__":
    main()
