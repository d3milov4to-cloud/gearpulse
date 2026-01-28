"""
AI Content Generation Engine
Generates high-quality, SEO-optimized product comparison content
"""

import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import json
import asyncio

import openai
from jinja2 import Template

from scrapers.base import Product, PricePoint

logger = logging.getLogger(__name__)


class ContentGenerator:
    """AI-powered content generation for product pages"""
    
    def __init__(self, db_session, openai_api_key: str):
        self.session = db_session
        openai.api_key = openai_api_key
        self.model = "gpt-4-turbo-preview"
        
        # Brand voice guidelines
        self.brand_voice = """
        You are a knowledgeable photography gear expert writing for GearPulse.io.
        
        Voice characteristics:
        - Professional but approachable
        - Data-driven and factual
        - Helpful without being pushy
        - Technical when needed, but accessible to beginners
        - Honest about pros and cons
        - Focuses on value, not just price
        
        Avoid:
        - Hyperbole or excessive excitement
        - Making definitive "best" claims without context
        - Ignoring cons or limitations
        - Affiliate disclosure spam (mention once at end)
        """
    
    async def generate_comparison_article(
        self,
        product_sku: str,
        competitors: List[str] = None
    ) -> Dict[str, Any]:
        """
        Generate comprehensive comparison article
        
        Args:
            product_sku: Primary product SKU
            competitors: List of competitor SKUs (auto-selected if None)
            
        Returns:
            Dictionary with article content and metadata
        """
        # Get product data
        product = self._get_product(product_sku)
        if not product:
            raise ValueError(f"Product {product_sku} not found")
        
        # Get current pricing
        prices = self._get_current_prices(product_sku)
        
        # Auto-select competitors if not provided
        if not competitors:
            competitors = self._find_similar_products(product, limit=3)
        
        # Get competitor data
        competitor_data = []
        for comp_sku in competitors:
            comp_product = self._get_product(comp_sku)
            comp_prices = self._get_current_prices(comp_sku)
            if comp_product:
                competitor_data.append({
                    'product': comp_product,
                    'prices': comp_prices
                })
        
        # Generate content using GPT-4
        content = await self._generate_with_ai(
            template_type='comparison',
            product=product,
            prices=prices,
            competitors=competitor_data
        )
        
        # Generate meta data
        meta = self._generate_metadata(product, content)
        
        return {
            'title': content['title'],
            'slug': product.slug,
            'content': content['body'],
            'excerpt': content['excerpt'],
            'meta_description': meta['description'],
            'featured_image': product.main_image_url,
            'category': product.category,
            'tags': meta['tags'],
            'schema_markup': self._generate_schema(product, prices),
            'last_updated': datetime.utcnow().isoformat()
        }
    
    async def generate_vs_article(
        self,
        product_a_sku: str,
        product_b_sku: str
    ) -> Dict[str, Any]:
        """
        Generate head-to-head comparison article
        
        Args:
            product_a_sku: First product SKU
            product_b_sku: Second product SKU
            
        Returns:
            Article content and metadata
        """
        # Get both products
        product_a = self._get_product(product_a_sku)
        product_b = self._get_product(product_b_sku)
        
        if not product_a or not product_b:
            raise ValueError("One or both products not found")
        
        # Get pricing
        prices_a = self._get_current_prices(product_a_sku)
        prices_b = self._get_current_prices(product_b_sku)
        
        # Generate content
        content = await self._generate_with_ai(
            template_type='versus',
            product_a=product_a,
            product_b=product_b,
            prices_a=prices_a,
            prices_b=prices_b
        )
        
        # Create slug
        slug = f"{product_a.slug}-vs-{product_b.slug}"
        
        return {
            'title': content['title'],
            'slug': slug,
            'content': content['body'],
            'excerpt': content['excerpt'],
            'meta_description': content['meta_description'],
            'featured_image': product_a.main_image_url,
            'category': product_a.category,
            'tags': [product_a.brand, product_b.brand, 'comparison', 'vs'],
            'schema_markup': self._generate_vs_schema(product_a, product_b, prices_a, prices_b),
            'last_updated': datetime.utcnow().isoformat()
        }
    
    async def generate_deal_alert_post(self, deal) -> Dict[str, Any]:
        """
        Generate deal alert blog post
        
        Args:
            deal: Deal object from DealDetector
            
        Returns:
            Deal post content
        """
        product = self._get_product(deal.product_sku)
        
        prompt = f"""
        Write a concise deal alert post for this photography gear:
        
        Product: {deal.product_name}
        Brand: {deal.brand}
        Current Price: ${deal.current_price:.2f}
        Original Price: ${deal.original_price:.2f}
        Discount: {deal.discount_percentage}%
        Retailer: {deal.retailer}
        {'HISTORICAL LOW PRICE' if deal.historical_low else ''}
        
        Requirements:
        - 150-200 words max
        - Lead with the discount and savings
        - Briefly explain why this product is noteworthy
        - Mention if it's a historical low
        - Include urgency without being pushy
        - End with clear call-to-action
        
        {self.brand_voice}
        """
        
        response = await openai.ChatCompletion.acreate(
            model=self.model,
            messages=[
                {"role": "system", "content": self.brand_voice},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=500
        )
        
        content = response.choices[0].message.content
        
        title = f"Deal Alert: {deal.product_name} - {deal.discount_percentage}% OFF"
        
        return {
            'title': title,
            'slug': f"deal-{deal.product_sku}-{datetime.utcnow().strftime('%Y%m%d')}",
            'content': content,
            'excerpt': f"{deal.discount_percentage}% off {deal.product_name} - Now ${deal.current_price:.2f}",
            'category': 'Deals',
            'tags': ['deals', deal.brand.lower(), product.category.lower()],
            'featured_image': deal.main_image_url,
            'deal_data': {
                'current_price': deal.current_price,
                'original_price': deal.original_price,
                'discount': deal.discount_percentage,
                'retailer': deal.retailer,
                'affiliate_url': deal.affiliate_url,
                'historical_low': deal.historical_low
            }
        }
    
    async def generate_buying_guide(
        self,
        category: str,
        subcategory: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate comprehensive buying guide
        
        Args:
            category: Product category
            subcategory: Optional subcategory
            
        Returns:
            Buying guide content
        """
        # Get top products in category
        products = self._get_category_products(category, subcategory, limit=10)
        
        # Get price ranges
        price_data = self._get_category_price_stats(category)
        
        prompt = f"""
        Write a comprehensive buying guide for {category} {'in ' + subcategory if subcategory else ''}.
        
        Current top products in this category:
        {self._format_products_for_prompt(products)}
        
        Price range: ${price_data['min']:.2f} - ${price_data['max']:.2f}
        Average price: ${price_data['average']:.2f}
        
        Structure:
        1. Introduction (what to consider, who this is for)
        2. Key specifications to understand
        3. Price tiers and what you get at each level
        4. Top recommendations by use case
        5. Common mistakes to avoid
        6. FAQ section
        
        Length: 1500-2000 words
        
        Include specific products where relevant, with current pricing.
        
        {self.brand_voice}
        """
        
        response = await openai.ChatCompletion.acreate(
            model=self.model,
            messages=[
                {"role": "system", "content": self.brand_voice},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=3000
        )
        
        content = response.choices[0].message.content
        
        title = f"Ultimate {category} Buying Guide [{datetime.utcnow().year}]"
        
        return {
            'title': title,
            'slug': f"{category.lower().replace(' ', '-')}-buying-guide",
            'content': content,
            'excerpt': f"Everything you need to know before buying {category}. Updated {datetime.utcnow().strftime('%B %Y')}.",
            'category': category,
            'tags': ['buying guide', category.lower()],
            'featured_image': products[0].main_image_url if products else None,
            'last_updated': datetime.utcnow().isoformat()
        }
    
    async def _generate_with_ai(self, template_type: str, **kwargs) -> Dict[str, str]:
        """
        Generate content using GPT-4
        
        Args:
            template_type: Type of content to generate
            **kwargs: Template variables
            
        Returns:
            Dictionary with generated content sections
        """
        if template_type == 'comparison':
            return await self._generate_comparison_content(**kwargs)
        elif template_type == 'versus':
            return await self._generate_versus_content(**kwargs)
        else:
            raise ValueError(f"Unknown template type: {template_type}")
    
    async def _generate_comparison_content(
        self,
        product,
        prices,
        competitors
    ) -> Dict[str, str]:
        """Generate comparison article content"""
        
        # Build competitor summary
        comp_summary = "\n".join([
            f"- {c['product'].name}: ${min(p['price'] for p in c['prices']) if c['prices'] else 'N/A'}"
            for c in competitors
        ])
        
        prompt = f"""
        Write a comprehensive comparison article for: {product.name}
        
        Current best price: ${min(p['price'] for p in prices) if prices else 'N/A'}
        
        Competing products:
        {comp_summary}
        
        Product specifications:
        {json.dumps(product.specifications, indent=2)}
        
        Structure:
        1. Introduction (100 words) - What this product is and who it's for
        2. Price comparison across retailers (current prices)
        3. Key features and specifications
        4. How it compares to alternatives
        5. Pros and cons
        6. Who should buy this
        7. Where to buy (list all retailers with current prices)
        
        Length: 800-1000 words
        
        Important:
        - Be objective and balanced
        - Use actual current pricing data provided
        - Mention specific specs that matter
        - Compare value, not just price
        
        {self.brand_voice}
        """
        
        response = await openai.ChatCompletion.acreate(
            model=self.model,
            messages=[
                {"role": "system", "content": self.brand_voice},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2000
        )
        
        body = response.choices[0].message.content
        
        # Generate title
        title = f"{product.name} Review & Price Comparison [{datetime.utcnow().strftime('%B %Y')}]"
        
        # Generate excerpt
        excerpt = f"Compare prices and features for the {product.name}. Currently starting at ${min(p['price'] for p in prices) if prices else 'N/A'} from {len(prices)} retailers."
        
        return {
            'title': title,
            'body': body,
            'excerpt': excerpt
        }
    
    async def _generate_versus_content(
        self,
        product_a,
        product_b,
        prices_a,
        prices_b
    ) -> Dict[str, str]:
        """Generate head-to-head comparison"""
        
        prompt = f"""
        Write a detailed head-to-head comparison: {product_a.name} vs {product_b.name}
        
        {product_a.name}:
        - Price: ${min(p['price'] for p in prices_a) if prices_a else 'N/A'}
        - Specs: {json.dumps(product_a.specifications, indent=2)}
        
        {product_b.name}:
        - Price: ${min(p['price'] for p in prices_b) if prices_b else 'N/A'}
        - Specs: {json.dumps(product_b.specifications, indent=2)}
        
        Structure:
        1. Quick answer (50 words) - Which is better for most people?
        2. Spec-by-spec comparison table
        3. Key differences that matter
        4. When to choose {product_a.name}
        5. When to choose {product_b.name}
        6. Price difference and value analysis
        7. Final verdict
        
        Length: 1000-1200 words
        
        Be specific about which product wins in each category and why.
        
        {self.brand_voice}
        """
        
        response = await openai.ChatCompletion.acreate(
            model=self.model,
            messages=[
                {"role": "system", "content": self.brand_voice},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2500
        )
        
        body = response.choices[0].message.content
        
        title = f"{product_a.name} vs {product_b.name}: Which Should You Buy?"
        
        excerpt = f"Detailed comparison of {product_a.name} and {product_b.name}. Find out which camera is right for your needs."
        
        meta_description = f"Compare {product_a.name} vs {product_b.name}. Detailed spec comparison, real-world performance, and price analysis to help you choose."
        
        return {
            'title': title,
            'body': body,
            'excerpt': excerpt,
            'meta_description': meta_description
        }
    
    def _get_product(self, sku: str):
        """Get product from database"""
        return self.session.query(Product).filter(Product.sku == sku).first()
    
    def _get_current_prices(self, product_sku: str) -> List[Dict]:
        """Get current prices from all retailers"""
        from sqlalchemy import desc
        
        # Get most recent price from each retailer
        prices = []
        retailers = self.session.query(PricePoint.retailer).filter(
            PricePoint.product_sku == product_sku
        ).distinct().all()
        
        for (retailer,) in retailers:
            latest = self.session.query(PricePoint).filter(
                PricePoint.product_sku == product_sku,
                PricePoint.retailer == retailer,
                PricePoint.in_stock == True
            ).order_by(desc(PricePoint.scraped_at)).first()
            
            if latest:
                prices.append({
                    'retailer': retailer,
                    'price': latest.price,
                    'url': latest.affiliate_url or latest.product_url,
                    'in_stock': latest.in_stock,
                    'shipping': latest.shipping_cost or 0
                })
        
        return sorted(prices, key=lambda x: x['price'])
    
    def _find_similar_products(self, product, limit: int = 3) -> List[str]:
        """Find similar products for comparison"""
        similar = self.session.query(Product).filter(
            Product.category == product.category,
            Product.sku != product.sku,
            Product.brand == product.brand  # Same brand initially
        ).limit(limit).all()
        
        # If not enough same-brand, add competitors
        if len(similar) < limit:
            competitors = self.session.query(Product).filter(
                Product.category == product.category,
                Product.sku != product.sku,
                Product.brand != product.brand
            ).limit(limit - len(similar)).all()
            similar.extend(competitors)
        
        return [p.sku for p in similar]
    
    def _get_category_products(self, category: str, subcategory: Optional[str], limit: int):
        """Get products in a category"""
        query = self.session.query(Product).filter(Product.category == category)
        
        if subcategory:
            query = query.filter(Product.subcategory == subcategory)
        
        return query.limit(limit).all()
    
    def _get_category_price_stats(self, category: str) -> Dict:
        """Get price statistics for a category"""
        from sqlalchemy import func
        
        stats = self.session.query(
            func.min(PricePoint.price),
            func.max(PricePoint.price),
            func.avg(PricePoint.price)
        ).join(Product).filter(
            Product.category == category,
            PricePoint.in_stock == True
        ).first()
        
        return {
            'min': float(stats[0]) if stats[0] else 0,
            'max': float(stats[1]) if stats[1] else 0,
            'average': float(stats[2]) if stats[2] else 0
        }
    
    def _format_products_for_prompt(self, products: List) -> str:
        """Format product list for AI prompt"""
        return "\n".join([
            f"- {p.name} ({p.brand}) - {p.category}"
            for p in products
        ])
    
    def _generate_metadata(self, product, content: Dict) -> Dict:
        """Generate SEO metadata"""
        description = f"Find the best prices for {product.name}. Compare specs, read reviews, and get the best deal from top retailers."
        
        tags = [
            product.brand.lower(),
            product.category.lower(),
            'review',
            'price comparison'
        ]
        
        return {
            'description': description,
            'tags': tags
        }
    
    def _generate_schema(self, product, prices: List[Dict]) -> Dict:
        """Generate Schema.org markup for SEO"""
        lowest_price = min(p['price'] for p in prices) if prices else 0
        
        return {
            "@context": "https://schema.org/",
            "@type": "Product",
            "name": product.name,
            "image": product.main_image_url,
            "description": product.meta_description or f"{product.brand} {product.name}",
            "brand": {
                "@type": "Brand",
                "name": product.brand
            },
            "offers": {
                "@type": "AggregateOffer",
                "lowPrice": lowest_price,
                "priceCurrency": "USD",
                "offerCount": len(prices)
            }
        }
    
    def _generate_vs_schema(self, product_a, product_b, prices_a, prices_b) -> Dict:
        """Generate comparison schema markup"""
        return {
            "@context": "https://schema.org",
            "@type": "ComparisonPage",
            "mainEntity": [
                self._generate_schema(product_a, prices_a),
                self._generate_schema(product_b, prices_b)
            ]
        }
