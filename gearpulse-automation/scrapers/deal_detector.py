"""
Deal Detection Engine
Identifies pricing anomalies and significant discounts
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from sqlalchemy import func, and_, desc
from sqlalchemy.orm import Session

from scrapers.base import Product, PricePoint

logger = logging.getLogger(__name__)


@dataclass
class Deal:
    """Represents a detected deal"""
    product_sku: str
    product_name: str
    brand: str
    retailer: str
    current_price: float
    original_price: float
    discount_percentage: float
    price_30d_avg: float
    price_90d_avg: float
    historical_low: bool
    deal_quality: str  # "excellent", "good", "fair"
    product_url: str
    affiliate_url: str
    main_image_url: str
    detected_at: datetime


class DealDetector:
    """Intelligent deal detection system"""
    
    # Deal quality thresholds
    EXCELLENT_THRESHOLD = 25  # 25%+ discount
    GOOD_THRESHOLD = 15       # 15-24% discount
    FAIR_THRESHOLD = 10       # 10-14% discount
    
    def __init__(self, db_session: Session):
        self.session = db_session
    
    def detect_deals(self, lookback_hours: int = 6) -> List[Deal]:
        """
        Detect deals from recent price updates
        
        Args:
            lookback_hours: How far back to check for new prices
            
        Returns:
            List of Deal objects
        """
        cutoff_time = datetime.utcnow() - timedelta(hours=lookback_hours)
        
        # Get recent price points
        recent_prices = self.session.query(PricePoint).filter(
            PricePoint.scraped_at >= cutoff_time,
            PricePoint.in_stock == True
        ).all()
        
        deals = []
        
        for price_point in recent_prices:
            # Skip if no original price
            if not price_point.original_price or price_point.original_price <= price_point.price:
                continue
            
            # Calculate discount
            discount = ((price_point.original_price - price_point.price) / 
                       price_point.original_price * 100)
            
            # Skip if discount too small
            if discount < self.FAIR_THRESHOLD:
                continue
            
            # Get product details
            product = self.session.query(Product).filter(
                Product.sku == price_point.product_sku
            ).first()
            
            if not product:
                continue
            
            # Get price history stats
            stats = self._get_price_stats(price_point.product_sku, price_point.retailer)
            
            # Determine deal quality
            deal_quality = self._assess_deal_quality(
                discount,
                price_point.price,
                stats
            )
            
            # Only create deal if it passes quality check
            if deal_quality:
                deal = Deal(
                    product_sku=price_point.product_sku,
                    product_name=product.name,
                    brand=product.brand,
                    retailer=price_point.retailer,
                    current_price=price_point.price,
                    original_price=price_point.original_price,
                    discount_percentage=round(discount, 1),
                    price_30d_avg=stats['avg_30d'],
                    price_90d_avg=stats['avg_90d'],
                    historical_low=stats['is_historical_low'],
                    deal_quality=deal_quality,
                    product_url=price_point.product_url,
                    affiliate_url=price_point.affiliate_url or price_point.product_url,
                    main_image_url=product.main_image_url,
                    detected_at=datetime.utcnow()
                )
                deals.append(deal)
                
                logger.info(f"Deal detected: {product.name} - {discount:.1f}% off ({deal_quality})")
        
        # Sort by deal quality and discount
        deals.sort(key=lambda x: (
            {'excellent': 3, 'good': 2, 'fair': 1}[x.deal_quality],
            x.discount_percentage
        ), reverse=True)
        
        return deals
    
    def _get_price_stats(self, product_sku: str, retailer: str) -> Dict[str, Any]:
        """Get historical price statistics"""
        now = datetime.utcnow()
        
        # 30-day average
        avg_30d_query = self.session.query(
            func.avg(PricePoint.price)
        ).filter(
            and_(
                PricePoint.product_sku == product_sku,
                PricePoint.retailer == retailer,
                PricePoint.scraped_at >= now - timedelta(days=30)
            )
        ).scalar()
        
        # 90-day average
        avg_90d_query = self.session.query(
            func.avg(PricePoint.price)
        ).filter(
            and_(
                PricePoint.product_sku == product_sku,
                PricePoint.retailer == retailer,
                PricePoint.scraped_at >= now - timedelta(days=90)
            )
        ).scalar()
        
        # All-time low
        min_price_query = self.session.query(
            func.min(PricePoint.price)
        ).filter(
            and_(
                PricePoint.product_sku == product_sku,
                PricePoint.retailer == retailer
            )
        ).scalar()
        
        # Get current price
        current_price_query = self.session.query(PricePoint.price).filter(
            and_(
                PricePoint.product_sku == product_sku,
                PricePoint.retailer == retailer
            )
        ).order_by(desc(PricePoint.scraped_at)).first()
        
        current_price = current_price_query[0] if current_price_query else None
        
        return {
            'avg_30d': float(avg_30d_query) if avg_30d_query else 0,
            'avg_90d': float(avg_90d_query) if avg_90d_query else 0,
            'historical_low': min_price_query,
            'is_historical_low': (current_price == min_price_query) if current_price and min_price_query else False
        }
    
    def _assess_deal_quality(
        self,
        discount: float,
        current_price: float,
        stats: Dict[str, Any]
    ) -> Optional[str]:
        """
        Assess deal quality based on multiple factors
        
        Returns:
            'excellent', 'good', 'fair', or None
        """
        # Historical low is automatically excellent
        if stats['is_historical_low'] and discount >= self.GOOD_THRESHOLD:
            return 'excellent'
        
        # Check against 30-day average
        if stats['avg_30d'] > 0:
            avg_discount = ((stats['avg_30d'] - current_price) / stats['avg_30d'] * 100)
            
            # Current price significantly below recent average
            if avg_discount >= 15:
                if discount >= self.EXCELLENT_THRESHOLD:
                    return 'excellent'
                elif discount >= self.GOOD_THRESHOLD:
                    return 'good'
        
        # Basic discount tiers
        if discount >= self.EXCELLENT_THRESHOLD:
            return 'excellent'
        elif discount >= self.GOOD_THRESHOLD:
            return 'good'
        elif discount >= self.FAIR_THRESHOLD:
            return 'fair'
        
        return None
    
    def get_top_deals(self, limit: int = 20, category: Optional[str] = None) -> List[Deal]:
        """
        Get top current deals
        
        Args:
            limit: Maximum number of deals to return
            category: Optional category filter
            
        Returns:
            List of top deals
        """
        # Get all current deals (last 24 hours)
        deals = self.detect_deals(lookback_hours=24)
        
        # Filter by category if specified
        if category:
            deals = [d for d in deals if self._get_product_category(d.product_sku) == category]
        
        return deals[:limit]
    
    def _get_product_category(self, product_sku: str) -> Optional[str]:
        """Get product category"""
        product = self.session.query(Product).filter(
            Product.sku == product_sku
        ).first()
        
        return product.category if product else None
    
    def get_price_trends(self, product_sku: str, days: int = 90) -> Dict[str, Any]:
        """
        Get price trend data for a product across all retailers
        
        Args:
            product_sku: Product SKU
            days: Number of days to analyze
            
        Returns:
            Dictionary with trend data
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        
        # Get all price points for this product
        price_points = self.session.query(PricePoint).filter(
            and_(
                PricePoint.product_sku == product_sku,
                PricePoint.scraped_at >= cutoff
            )
        ).order_by(PricePoint.scraped_at).all()
        
        # Group by retailer
        by_retailer = {}
        for pp in price_points:
            if pp.retailer not in by_retailer:
                by_retailer[pp.retailer] = []
            by_retailer[pp.retailer].append({
                'date': pp.scraped_at.isoformat(),
                'price': pp.price,
                'in_stock': pp.in_stock
            })
        
        # Calculate statistics
        all_prices = [pp.price for pp in price_points if pp.in_stock]
        
        trend_data = {
            'product_sku': product_sku,
            'retailers': by_retailer,
            'statistics': {
                'current_low': min(all_prices) if all_prices else None,
                'current_high': max(all_prices) if all_prices else None,
                'average': sum(all_prices) / len(all_prices) if all_prices else None,
                'data_points': len(price_points)
            }
        }
        
        return trend_data


class DealNotifier:
    """Handle deal notifications and alerts"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
    
    async def send_deal_alert(self, deal: Deal):
        """
        Send deal alert through multiple channels
        
        Args:
            deal: Deal object to notify about
        """
        # Email notification
        if self.config.get('email_enabled'):
            await self._send_email_alert(deal)
        
        # Social media posting
        if self.config.get('twitter_enabled'):
            await self._post_to_twitter(deal)
        
        if self.config.get('reddit_enabled'):
            await self._post_to_reddit(deal)
        
        logger.info(f"Sent alerts for deal: {deal.product_name}")
    
    async def _send_email_alert(self, deal: Deal):
        """Send email to subscribers"""
        # Implementation would use email service (SendGrid, AWS SES, etc.)
        subject = f"🔥 {deal.deal_quality.title()} Deal: {deal.product_name}"
        body = f"""
        {deal.discount_percentage}% OFF - {deal.product_name}
        
        Was: ${deal.original_price:.2f}
        Now: ${deal.current_price:.2f}
        You Save: ${deal.original_price - deal.current_price:.2f}
        
        Retailer: {deal.retailer}
        
        Shop Now: {deal.affiliate_url}
        
        Deal Quality: {deal.deal_quality.upper()}
        {' (Historical Low!)' if deal.historical_low else ''}
        """
        
        logger.info(f"Email alert prepared: {subject}")
    
    async def _post_to_twitter(self, deal: Deal):
        """Post deal to Twitter"""
        tweet = f"""
🔥 {deal.discount_percentage}% OFF: {deal.product_name}

💰 ${deal.current_price:.2f} (was ${deal.original_price:.2f})
🏪 {deal.retailer}
{'⭐ Historical Low!' if deal.historical_low else ''}

{deal.affiliate_url}

#photography #deals #camera
        """.strip()
        
        logger.info(f"Twitter post prepared: {len(tweet)} chars")
    
    async def _post_to_reddit(self, deal: Deal):
        """Post deal to relevant subreddits"""
        # Target subreddits: r/photography, r/cameras, r/photomarket
        title = f"{deal.product_name} - {deal.discount_percentage}% OFF (${deal.current_price:.2f})"
        
        body = f"""
**{deal.product_name}**

* **Current Price:** ${deal.current_price:.2f}
* **Regular Price:** ${deal.original_price:.2f}
* **Discount:** {deal.discount_percentage}% OFF
* **Retailer:** {deal.retailer}
* {'**Historical Low!**' if deal.historical_low else ''}

[Shop Now]({deal.affiliate_url})

*This is an affiliate link. Price and availability subject to change.*
        """
        
        logger.info(f"Reddit post prepared: {title}")


# Example usage and testing
if __name__ == "__main__":
    from scrapers.base import get_db_session
    
    # Initialize
    db_session = get_db_session("postgresql://localhost/gearpulse")
    detector = DealDetector(db_session)
    
    # Detect deals
    deals = detector.detect_deals(lookback_hours=24)
    
    print(f"\n{'='*60}")
    print(f"Found {len(deals)} deals in the last 24 hours")
    print(f"{'='*60}\n")
    
    for deal in deals[:10]:  # Top 10
        print(f"{deal.deal_quality.upper()}: {deal.product_name}")
        print(f"  {deal.discount_percentage}% OFF - ${deal.current_price:.2f}")
        print(f"  Retailer: {deal.retailer}")
        if deal.historical_low:
            print(f"  ⭐ HISTORICAL LOW")
        print()
