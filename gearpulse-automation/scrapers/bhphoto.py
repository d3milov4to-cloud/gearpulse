"""
B&H Photo Video Scraper
Primary affiliate partner (12-15% commission)
"""

import re
import json
from typing import List, Optional, Dict, Any
from decimal import Decimal
import logging

from scrapers.base import BaseScraper, ProductData

logger = logging.getLogger(__name__)


class BHPhotoScraper(BaseScraper):
    """Scraper for B&H Photo Video"""
    
    BASE_URL = "https://www.bhphotovideo.com"
    SEARCH_URL = "https://www.bhphotovideo.com/c/search"
    
    def __init__(self, db_session, config: Dict[str, Any]):
        super().__init__(db_session, config)
        self.affiliate_id = config.get('bh_affiliate_id', '')
    
    async def scrape_product(self, product_url: str) -> Optional[ProductData]:
        """
        Scrape individual product from B&H
        
        Args:
            product_url: Full URL to product page
            
        Returns:
            ProductData object or None if scraping fails
        """
        try:
            html = await self.fetch_page(product_url, use_proxy=True)
            if not html:
                return None
            
            soup = self.parse_html(html)
            
            # Extract SKU from URL or page
            sku = self._extract_sku(product_url, soup)
            if not sku:
                logger.error(f"Could not extract SKU from {product_url}")
                return None
            
            # Extract basic info
            name = self._extract_name(soup)
            brand = self._extract_brand(soup)
            category, subcategory = self._extract_categories(soup)
            
            # Extract pricing
            price_data = self._extract_price(soup)
            if not price_data:
                logger.error(f"Could not extract price for {product_url}")
                return None
            
            # Extract availability
            availability = self._extract_availability(soup)
            
            # Extract specifications
            specs = self._extract_specifications(soup)
            
            # Extract images
            main_image, additional_images = self._extract_images(soup)
            
            # Build affiliate URL
            affiliate_url = self._build_affiliate_url(product_url)
            
            product_data = ProductData(
                sku=sku,
                name=name,
                brand=brand,
                category=category,
                subcategory=subcategory,
                price=price_data['price'],
                original_price=price_data.get('original_price'),
                in_stock=availability['in_stock'],
                stock_level=availability['stock_level'],
                retailer='BH Photo Video',
                product_url=product_url,
                affiliate_url=affiliate_url,
                specifications=specs,
                main_image_url=main_image,
                image_urls=additional_images,
                shipping_cost=price_data.get('shipping_cost'),
                ships_within_days=availability.get('ships_within_days')
            )
            
            logger.info(f"Successfully scraped: {name}")
            return product_data
            
        except Exception as e:
            logger.error(f"Error scraping {product_url}: {str(e)}", exc_info=True)
            return None
    
    async def discover_products(self, category: str, max_pages: int = 5) -> List[str]:
        """
        Discover product URLs from category pages
        
        Args:
            category: Category slug (e.g., "mirrorless-cameras")
            max_pages: Maximum number of pages to scrape
            
        Returns:
            List of product URLs
        """
        product_urls = []
        
        for page in range(1, max_pages + 1):
            try:
                search_url = f"{self.SEARCH_URL}?N={category}&srtclk=itemspp&page={page}"
                html = await self.fetch_page(search_url, use_proxy=True)
                
                if not html:
                    break
                
                soup = self.parse_html(html)
                
                # Find product links
                product_links = soup.find_all('a', {'data-selenium': 'itemTitle'})
                
                for link in product_links:
                    href = link.get('href')
                    if href:
                        full_url = self.BASE_URL + href if href.startswith('/') else href
                        product_urls.append(full_url)
                
                logger.info(f"Found {len(product_links)} products on page {page} of {category}")
                
                # Check if there's a next page
                next_button = soup.find('a', {'aria-label': 'Next Page'})
                if not next_button:
                    break
                    
            except Exception as e:
                logger.error(f"Error discovering products on page {page}: {str(e)}")
                break
        
        logger.info(f"Discovered {len(product_urls)} total products in {category}")
        return list(set(product_urls))  # Remove duplicates
    
    def _extract_sku(self, url: str, soup) -> Optional[str]:
        """Extract product SKU"""
        # Try URL pattern first
        url_match = re.search(r'/c/product/(\d+)-[A-Z]+', url)
        if url_match:
            return url_match.group(1)
        
        # Try meta tag
        sku_meta = soup.find('meta', {'property': 'product:retailer_item_id'})
        if sku_meta:
            return sku_meta.get('content')
        
        # Try data attribute
        product_div = soup.find('div', {'data-selenium': 'productPage'})
        if product_div:
            return product_div.get('data-product-id')
        
        return None
    
    def _extract_name(self, soup) -> str:
        """Extract product name"""
        # Try h1 tag
        h1 = soup.find('h1', {'data-selenium': 'productTitle'})
        if h1:
            return h1.get_text(strip=True)
        
        # Try meta tag
        og_title = soup.find('meta', {'property': 'og:title'})
        if og_title:
            return og_title.get('content')
        
        return "Unknown Product"
    
    def _extract_brand(self, soup) -> str:
        """Extract brand name"""
        # Try meta tag
        brand_meta = soup.find('meta', {'property': 'product:brand'})
        if brand_meta:
            return brand_meta.get('content')
        
        # Try breadcrumb
        breadcrumb = soup.find('ol', {'itemtype': 'https://schema.org/BreadcrumbList'})
        if breadcrumb:
            items = breadcrumb.find_all('li')
            if len(items) > 1:
                brand_link = items[1].find('a')
                if brand_link:
                    return brand_link.get_text(strip=True)
        
        # Extract from title (first word is often brand)
        title = self._extract_name(soup)
        return title.split()[0] if title else "Unknown"
    
    def _extract_categories(self, soup) -> tuple:
        """Extract category and subcategory"""
        breadcrumb = soup.find('ol', {'itemtype': 'https://schema.org/BreadcrumbList'})
        
        if breadcrumb:
            items = breadcrumb.find_all('li')
            category = items[-2].get_text(strip=True) if len(items) > 1 else "Uncategorized"
            subcategory = items[-1].get_text(strip=True) if len(items) > 2 else None
            return category, subcategory
        
        return "Uncategorized", None
    
    def _extract_price(self, soup) -> Optional[Dict]:
        """Extract pricing information"""
        try:
            price_data = {}
            
            # Current price
            price_div = soup.find('div', {'data-selenium': 'pricingPrice'})
            if price_div:
                price_text = price_div.get_text(strip=True)
                price_match = re.search(r'\$?([\d,]+\.\d{2})', price_text)
                if price_match:
                    price_data['price'] = float(price_match.group(1).replace(',', ''))
            
            # Original price (if on sale)
            original_price_div = soup.find('div', {'data-selenium': 'wasPricingPrice'})
            if original_price_div:
                original_text = original_price_div.get_text(strip=True)
                original_match = re.search(r'\$?([\d,]+\.\d{2})', original_text)
                if original_match:
                    price_data['original_price'] = float(original_match.group(1).replace(',', ''))
            
            # Shipping cost
            shipping_div = soup.find('div', {'data-selenium': 'shippingPrice'})
            if shipping_div:
                shipping_text = shipping_div.get_text(strip=True)
                if 'Free' in shipping_text:
                    price_data['shipping_cost'] = 0.0
                else:
                    shipping_match = re.search(r'\$?([\d.]+)', shipping_text)
                    if shipping_match:
                        price_data['shipping_cost'] = float(shipping_match.group(1))
            
            return price_data if 'price' in price_data else None
            
        except Exception as e:
            logger.error(f"Error extracting price: {str(e)}")
            return None
    
    def _extract_availability(self, soup) -> Dict:
        """Extract stock availability"""
        availability = {
            'in_stock': False,
            'stock_level': 'out',
            'ships_within_days': None
        }
        
        # Check stock status
        stock_div = soup.find('div', {'data-selenium': 'stockStatus'})
        if stock_div:
            stock_text = stock_div.get_text(strip=True).lower()
            
            if 'in stock' in stock_text or 'available' in stock_text:
                availability['in_stock'] = True
                availability['stock_level'] = 'high'
            elif 'low stock' in stock_text:
                availability['in_stock'] = True
                availability['stock_level'] = 'low'
            elif 'ships in' in stock_text:
                availability['in_stock'] = True
                availability['stock_level'] = 'medium'
                
                # Extract ship days
                days_match = re.search(r'(\d+)[-\s]?(\d+)?\s*days?', stock_text)
                if days_match:
                    availability['ships_within_days'] = int(days_match.group(1))
        
        return availability
    
    def _extract_specifications(self, soup) -> Dict[str, Any]:
        """Extract product specifications"""
        specs = {}
        
        # Find specs section
        specs_section = soup.find('div', {'data-selenium': 'specsSection'})
        
        if specs_section:
            spec_rows = specs_section.find_all('div', {'class': 'row'})
            
            for row in spec_rows:
                label = row.find('div', {'class': 'col-xs-5'})
                value = row.find('div', {'class': 'col-xs-7'})
                
                if label and value:
                    key = label.get_text(strip=True)
                    val = value.get_text(strip=True)
                    specs[key] = val
        
        # Try alternative structure
        if not specs:
            spec_list = soup.find('ul', {'class': 'specs-list'})
            if spec_list:
                items = spec_list.find_all('li')
                for item in items:
                    text = item.get_text(strip=True)
                    if ':' in text:
                        key, val = text.split(':', 1)
                        specs[key.strip()] = val.strip()
        
        return specs
    
    def _extract_images(self, soup) -> tuple:
        """Extract product images"""
        main_image = None
        additional_images = []
        
        # Main image
        main_img = soup.find('img', {'data-selenium': 'heroImage'})
        if main_img:
            main_image = main_img.get('src')
            # Get high-res version
            if main_image:
                main_image = re.sub(r'/images/\w+/', '/images/images500x500/', main_image)
        
        # Additional images
        image_gallery = soup.find('div', {'data-selenium': 'imageGallery'})
        if image_gallery:
            thumbnails = image_gallery.find_all('img')
            for thumb in thumbnails:
                img_url = thumb.get('src')
                if img_url and img_url != main_image:
                    # Get high-res version
                    img_url = re.sub(r'/images/\w+/', '/images/images500x500/', img_url)
                    additional_images.append(img_url)
        
        return main_image, additional_images
    
    def _build_affiliate_url(self, product_url: str) -> str:
        """Add affiliate parameters to URL"""
        if self.affiliate_id:
            separator = '&' if '?' in product_url else '?'
            return f"{product_url}{separator}BI={self.affiliate_id}"
        return product_url


# Category mapping for product discovery
BH_CATEGORIES = {
    # Cameras
    'mirrorless_cameras': '4288586808',
    'dslr_cameras': '4288584247',
    'medium_format': '4077335619',
    'cinema_cameras': '4077348069',
    
    # Lenses
    'canon_rf_lenses': '3880662927',
    'canon_ef_lenses': '3880662926',
    'sony_e_lenses': '3880663927',
    'nikon_z_lenses': '3880664927',
    'fuji_x_lenses': '3880665927',
    
    # Accessories
    'tripods': '4077619419',
    'camera_bags': '4077354869',
    'memory_cards': '4077346569',
    'camera_batteries': '4077341269',
    'lens_filters': '4077622519',
    
    # Lighting
    'continuous_lighting': '4077630719',
    'flash_strobes': '4077629619',
    'light_modifiers': '4077631819',
}


async def scrape_all_categories(db_session, config: Dict[str, Any]):
    """Scrape all product categories from B&H"""
    scraper = BHPhotoScraper(db_session, config)
    
    all_products = []
    
    for category_name, category_id in BH_CATEGORIES.items():
        logger.info(f"Discovering products in {category_name}...")
        products = await scraper.discover_products(category_id, max_pages=3)
        all_products.extend(products)
        
        logger.info(f"Starting to scrape {len(products)} products from {category_name}...")
        await scraper.run_scraping_job(products)
    
    logger.info(f"Completed scraping {len(all_products)} total products from B&H")
