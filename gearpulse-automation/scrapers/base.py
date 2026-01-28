"""
GearPulse Scraping Engine
High-performance, fault-tolerant web scraping for photography gear
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Optional, Dict, Any
import hashlib
import json

import aiohttp
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
import backoff
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, JSON, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import insert

# Configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

Base = declarative_base()


# Database Models
class Product(Base):
    """Core product information"""
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    sku = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    brand = Column(String, nullable=False, index=True)
    category = Column(String, nullable=False, index=True)
    subcategory = Column(String)
    
    # Specifications stored as JSON
    specifications = Column(JSON)
    
    # Images
    main_image_url = Column(String)
    image_urls = Column(JSON)  # List of additional images
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active = Column(Boolean, default=True)
    
    # SEO
    slug = Column(String, unique=True, index=True)
    meta_description = Column(String)


class PricePoint(Base):
    """Time-series pricing data"""
    __tablename__ = 'price_points'
    
    id = Column(Integer, primary_key=True)
    product_sku = Column(String, nullable=False, index=True)
    retailer = Column(String, nullable=False, index=True)
    
    # Pricing
    price = Column(Float, nullable=False)
    original_price = Column(Float)  # MSRP or previous price
    currency = Column(String, default='USD')
    
    # Availability
    in_stock = Column(Boolean, default=True)
    stock_level = Column(String)  # "high", "medium", "low", "out"
    
    # Shipping
    shipping_cost = Column(Float)
    ships_within_days = Column(Integer)
    
    # URL
    product_url = Column(String, nullable=False)
    affiliate_url = Column(String)
    
    # Timestamp
    scraped_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Deal detection
    is_deal = Column(Boolean, default=False)
    discount_percentage = Column(Float)


class ScrapingJob(Base):
    """Track scraping job history"""
    __tablename__ = 'scraping_jobs'
    
    id = Column(Integer, primary_key=True)
    job_id = Column(String, unique=True, nullable=False)
    retailer = Column(String, nullable=False)
    
    # Status
    status = Column(String)  # "running", "completed", "failed"
    products_scraped = Column(Integer, default=0)
    products_failed = Column(Integer, default=0)
    
    # Timing
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)
    
    # Error tracking
    errors = Column(JSON)


@dataclass
class ProductData:
    """Standardized product data structure"""
    sku: str
    name: str
    brand: str
    category: str
    subcategory: Optional[str]
    price: float
    original_price: Optional[float]
    in_stock: bool
    retailer: str
    product_url: str
    affiliate_url: Optional[str]
    specifications: Dict[str, Any]
    main_image_url: Optional[str]
    image_urls: List[str]
    stock_level: str = "unknown"
    shipping_cost: Optional[float] = None
    ships_within_days: Optional[int] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return asdict(self)
    
    def generate_slug(self) -> str:
        """Generate SEO-friendly slug"""
        base = f"{self.brand}-{self.name}".lower()
        base = base.replace(' ', '-').replace('/', '-')
        # Remove special characters
        import re
        base = re.sub(r'[^a-z0-9-]', '', base)
        return base
    
    def calculate_discount(self) -> Optional[float]:
        """Calculate discount percentage"""
        if self.original_price and self.original_price > self.price:
            return round(((self.original_price - self.price) / self.original_price) * 100, 1)
        return None


class BaseScraper(ABC):
    """Abstract base class for all scrapers"""
    
    def __init__(self, db_session, config: Dict[str, Any]):
        self.session = db_session
        self.config = config
        self.retailer_name = self.__class__.__name__.replace('Scraper', '')
        self.ua = UserAgent()
        self.job_id = self._generate_job_id()
        
    def _generate_job_id(self) -> str:
        """Generate unique job ID"""
        timestamp = datetime.utcnow().isoformat()
        return hashlib.md5(f"{self.retailer_name}-{timestamp}".encode()).hexdigest()[:12]
    
    @abstractmethod
    async def scrape_product(self, product_identifier: str) -> Optional[ProductData]:
        """Scrape a single product - must be implemented by each retailer"""
        pass
    
    @abstractmethod
    async def discover_products(self, category: str) -> List[str]:
        """Discover product identifiers in a category"""
        pass
    
    def get_headers(self) -> Dict[str, str]:
        """Generate request headers"""
        return {
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
    
    @backoff.on_exception(
        backoff.expo,
        (aiohttp.ClientError, asyncio.TimeoutError),
        max_tries=3,
        max_time=30
    )
    async def fetch_page(self, url: str, use_proxy: bool = True) -> Optional[str]:
        """Fetch page content with retry logic"""
        try:
            request_url = url
            
            # Use ScraperAPI if enabled and proxy requested
            if use_proxy and self.config.get('scraperapi_key'):
                proxy_url = 'http://api.scraperapi.com'
                params = {
                    'api_key': self.config['scraperapi_key'],
                    'url': url,
                    'render': 'false'  # Set to true for JS-heavy pages
                }
                request_url = f"{proxy_url}?{'&'.join(f'{k}={v}' for k, v in params.items())}"
            
            async with aiohttp.ClientSession() as client:
                async with client.get(
                    request_url,
                    headers=self.get_headers(),
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as response:
                    if response.status == 200:
                        return await response.text()
                    else:
                        logger.warning(f"Non-200 status: {response.status} for {url}")
                        return None
                        
        except Exception as e:
            logger.error(f"Error fetching {url}: {str(e)}")
            raise
    
    def parse_html(self, html: str) -> BeautifulSoup:
        """Parse HTML content"""
        return BeautifulSoup(html, 'lxml')
    
    def save_product(self, product_data: ProductData):
        """Save product and price data to database"""
        try:
            # Upsert product
            product_dict = {
                'sku': product_data.sku,
                'name': product_data.name,
                'brand': product_data.brand,
                'category': product_data.category,
                'subcategory': product_data.subcategory,
                'specifications': product_data.specifications,
                'main_image_url': product_data.main_image_url,
                'image_urls': product_data.image_urls,
                'slug': product_data.generate_slug(),
                'updated_at': datetime.utcnow()
            }
            
            stmt = insert(Product).values(product_dict)
            stmt = stmt.on_conflict_do_update(
                index_elements=['sku'],
                set_=product_dict
            )
            self.session.execute(stmt)
            
            # Insert price point
            discount = product_data.calculate_discount()
            is_deal = discount and discount >= 15  # 15% or more = deal
            
            price_point = PricePoint(
                product_sku=product_data.sku,
                retailer=product_data.retailer,
                price=product_data.price,
                original_price=product_data.original_price,
                in_stock=product_data.in_stock,
                stock_level=product_data.stock_level,
                shipping_cost=product_data.shipping_cost,
                ships_within_days=product_data.ships_within_days,
                product_url=product_data.product_url,
                affiliate_url=product_data.affiliate_url,
                is_deal=is_deal,
                discount_percentage=discount
            )
            
            self.session.add(price_point)
            self.session.commit()
            
            logger.info(f"Saved product: {product_data.sku} - {product_data.name}")
            
        except Exception as e:
            logger.error(f"Error saving product {product_data.sku}: {str(e)}")
            self.session.rollback()
    
    async def run_scraping_job(self, product_identifiers: List[str]):
        """Execute scraping job for multiple products"""
        job = ScrapingJob(
            job_id=self.job_id,
            retailer=self.retailer_name,
            status='running'
        )
        self.session.add(job)
        self.session.commit()
        
        successful = 0
        failed = 0
        errors = []
        
        try:
            for identifier in product_identifiers:
                try:
                    product_data = await self.scrape_product(identifier)
                    if product_data:
                        self.save_product(product_data)
                        successful += 1
                    else:
                        failed += 1
                        
                except Exception as e:
                    failed += 1
                    errors.append({
                        'identifier': identifier,
                        'error': str(e)
                    })
                    logger.error(f"Failed to scrape {identifier}: {str(e)}")
                
                # Rate limiting
                await asyncio.sleep(self.config.get('delay_between_requests', 2))
            
            # Update job
            job.status = 'completed'
            job.products_scraped = successful
            job.products_failed = failed
            job.completed_at = datetime.utcnow()
            job.errors = errors
            self.session.commit()
            
            logger.info(f"Job {self.job_id} completed: {successful} successful, {failed} failed")
            
        except Exception as e:
            job.status = 'failed'
            job.errors = [{'error': str(e)}]
            self.session.commit()
            logger.error(f"Job {self.job_id} failed: {str(e)}")


# Database utilities
def get_db_session(database_url: str):
    """Create database session"""
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    return Session()


def init_database(database_url: str):
    """Initialize database with tables"""
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    logger.info("Database initialized successfully")


# Example configuration
DEFAULT_CONFIG = {
    'scraperapi_key': 'YOUR_SCRAPERAPI_KEY',
    'database_url': 'postgresql://user:password@localhost:5432/gearpulse',
    'delay_between_requests': 2,  # seconds
    'concurrent_scrapers': 3,
    'user_agent_rotation': True,
    'proxy_rotation': True,
}
