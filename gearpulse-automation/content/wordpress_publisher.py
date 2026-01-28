"""
WordPress Publisher
Automatically publishes generated content to WordPress via REST API
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
import base64
import asyncio

import aiohttp
from slugify import slugify

logger = logging.getLogger(__name__)


class WordPressPublisher:
    """Handles automated publishing to WordPress"""
    
    def __init__(self, config: Dict[str, Any]):
        self.site_url = config['wordpress_url'].rstrip('/')
        self.api_base = f"{self.site_url}/wp-json/wp/v2"
        self.username = config['wordpress_username']
        self.password = config['wordpress_app_password']
        
        # Create auth header
        credentials = f"{self.username}:{self.password}"
        token = base64.b64encode(credentials.encode()).decode('utf-8')
        self.headers = {
            'Authorization': f'Basic {token}',
            'Content-Type': 'application/json'
        }
    
    async def publish_post(
        self,
        content: Dict[str, Any],
        status: str = 'publish',
        post_type: str = 'post'
    ) -> Optional[int]:
        """
        Publish a post to WordPress
        
        Args:
            content: Content dictionary from ContentGenerator
            status: 'draft', 'publish', or 'private'
            post_type: 'post' or 'page'
            
        Returns:
            WordPress post ID or None if failed
        """
        try:
            # Get or create category
            category_id = await self._get_or_create_category(content.get('category', 'Uncategorized'))
            
            # Get or create tags
            tag_ids = await self._get_or_create_tags(content.get('tags', []))
            
            # Upload featured image if provided
            featured_image_id = None
            if content.get('featured_image'):
                featured_image_id = await self._upload_media(
                    content['featured_image'],
                    content['title']
                )
            
            # Prepare post data
            post_data = {
                'title': content['title'],
                'content': self._format_content(content),
                'excerpt': content.get('excerpt', ''),
                'slug': content.get('slug', slugify(content['title'])),
                'status': status,
                'categories': [category_id] if category_id else [],
                'tags': tag_ids,
                'meta': {
                    'last_price_update': content.get('last_updated', datetime.utcnow().isoformat())
                }
            }
            
            # Add featured image if uploaded
            if featured_image_id:
                post_data['featured_media'] = featured_image_id
            
            # Add custom fields for deal posts
            if 'deal_data' in content:
                post_data['meta'].update({
                    'deal_price': content['deal_data']['current_price'],
                    'deal_original_price': content['deal_data']['original_price'],
                    'deal_discount': content['deal_data']['discount'],
                    'deal_retailer': content['deal_data']['retailer'],
                    'deal_url': content['deal_data']['affiliate_url'],
                    'is_historical_low': content['deal_data'].get('historical_low', False)
                })
            
            # Check if post already exists
            existing_id = await self._find_existing_post(post_data['slug'])
            
            if existing_id:
                # Update existing post
                logger.info(f"Updating existing post: {content['title']}")
                return await self._update_post(existing_id, post_data)
            else:
                # Create new post
                logger.info(f"Creating new post: {content['title']}")
                return await self._create_post(post_data)
                
        except Exception as e:
            logger.error(f"Error publishing post: {str(e)}", exc_info=True)
            return None
    
    async def _create_post(self, post_data: Dict) -> Optional[int]:
        """Create a new WordPress post"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.api_base}/posts",
                headers=self.headers,
                json=post_data
            ) as response:
                if response.status == 201:
                    data = await response.json()
                    post_id = data['id']
                    logger.info(f"Successfully created post ID: {post_id}")
                    return post_id
                else:
                    error = await response.text()
                    logger.error(f"Failed to create post: {response.status} - {error}")
                    return None
    
    async def _update_post(self, post_id: int, post_data: Dict) -> Optional[int]:
        """Update an existing WordPress post"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.api_base}/posts/{post_id}",
                headers=self.headers,
                json=post_data
            ) as response:
                if response.status == 200:
                    logger.info(f"Successfully updated post ID: {post_id}")
                    return post_id
                else:
                    error = await response.text()
                    logger.error(f"Failed to update post: {response.status} - {error}")
                    return None
    
    async def _find_existing_post(self, slug: str) -> Optional[int]:
        """Check if a post with this slug already exists"""
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.api_base}/posts",
                headers=self.headers,
                params={'slug': slug}
            ) as response:
                if response.status == 200:
                    posts = await response.json()
                    if posts:
                        return posts[0]['id']
        return None
    
    async def _get_or_create_category(self, category_name: str) -> Optional[int]:
        """Get category ID or create if doesn't exist"""
        # First, try to find existing category
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.api_base}/categories",
                headers=self.headers,
                params={'search': category_name}
            ) as response:
                if response.status == 200:
                    categories = await response.json()
                    for cat in categories:
                        if cat['name'].lower() == category_name.lower():
                            return cat['id']
            
            # Create new category if not found
            async with session.post(
                f"{self.api_base}/categories",
                headers=self.headers,
                json={'name': category_name, 'slug': slugify(category_name)}
            ) as response:
                if response.status == 201:
                    data = await response.json()
                    logger.info(f"Created new category: {category_name}")
                    return data['id']
        
        return None
    
    async def _get_or_create_tags(self, tag_names: List[str]) -> List[int]:
        """Get or create multiple tags"""
        tag_ids = []
        
        for tag_name in tag_names:
            # Try to find existing tag
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.api_base}/tags",
                    headers=self.headers,
                    params={'search': tag_name}
                ) as response:
                    if response.status == 200:
                        tags = await response.json()
                        for tag in tags:
                            if tag['name'].lower() == tag_name.lower():
                                tag_ids.append(tag['id'])
                                continue
                
                # Create new tag if not found
                if not any(True for _ in range(len(tag_ids))):
                    async with session.post(
                        f"{self.api_base}/tags",
                        headers=self.headers,
                        json={'name': tag_name, 'slug': slugify(tag_name)}
                    ) as response:
                        if response.status == 201:
                            data = await response.json()
                            tag_ids.append(data['id'])
        
        return tag_ids
    
    async def _upload_media(self, image_url: str, title: str) -> Optional[int]:
        """Upload image from URL to WordPress media library"""
        try:
            # Download image
            async with aiohttp.ClientSession() as session:
                async with session.get(image_url) as response:
                    if response.status != 200:
                        return None
                    
                    image_data = await response.read()
                    content_type = response.headers.get('Content-Type', 'image/jpeg')
                    
                    # Determine file extension
                    ext = '.jpg'
                    if 'png' in content_type:
                        ext = '.png'
                    elif 'webp' in content_type:
                        ext = '.webp'
                    
                    filename = f"{slugify(title)}{ext}"
                    
                    # Upload to WordPress
                    upload_headers = self.headers.copy()
                    upload_headers['Content-Type'] = content_type
                    upload_headers['Content-Disposition'] = f'attachment; filename="{filename}"'
                    
                    async with session.post(
                        f"{self.api_base}/media",
                        headers=upload_headers,
                        data=image_data
                    ) as upload_response:
                        if upload_response.status == 201:
                            data = await upload_response.json()
                            logger.info(f"Uploaded media: {filename} (ID: {data['id']})")
                            return data['id']
                        else:
                            error = await upload_response.text()
                            logger.error(f"Failed to upload media: {error}")
                            return None
                            
        except Exception as e:
            logger.error(f"Error uploading media: {str(e)}")
            return None
    
    def _format_content(self, content: Dict) -> str:
        """
        Format content for WordPress with proper HTML structure
        
        Adds:
        - Price comparison tables
        - Affiliate disclosure
        - Schema markup
        - Last updated notice
        """
        html_parts = []
        
        # Add last updated notice for price pages
        if content.get('last_updated'):
            updated_date = datetime.fromisoformat(content['last_updated'])
            html_parts.append(
                f'<div class="price-update-notice">'
                f'<em>Prices last updated: {updated_date.strftime("%B %d, %Y at %I:%M %p")}</em>'
                f'</div>'
            )
        
        # Add deal banner for deal posts
        if content.get('deal_data'):
            deal = content['deal_data']
            html_parts.append(
                f'<div class="deal-banner" style="background: #ff4444; color: white; padding: 20px; margin: 20px 0; border-radius: 8px;">'
                f'<h3 style="margin: 0 0 10px 0;">🔥 Active Deal Alert</h3>'
                f'<p style="font-size: 24px; margin: 0;"><strong>${deal["current_price"]:.2f}</strong> '
                f'<span style="text-decoration: line-through; opacity: 0.7;">${deal["original_price"]:.2f}</span></p>'
                f'<p style="margin: 10px 0 0 0;">Save {deal["discount"]}% at {deal["retailer"]}</p>'
                f'{"<p><strong>⭐ HISTORICAL LOW PRICE</strong></p>" if deal.get("historical_low") else ""}'
                f'<a href="{deal["affiliate_url"]}" class="deal-button" style="display: inline-block; background: white; color: #ff4444; padding: 12px 24px; text-decoration: none; border-radius: 4px; font-weight: bold; margin-top: 10px;">View Deal →</a>'
                f'</div>'
            )
        
        # Main content
        html_parts.append(content['content'])
        
        # Add affiliate disclosure
        html_parts.append(
            '<div class="affiliate-disclosure" style="border-top: 1px solid #ddd; padding-top: 20px; margin-top: 40px; font-size: 14px; color: #666;">'
            '<p><em>Disclosure: GearPulse.io participates in affiliate programs. '
            'When you purchase through our links, we may earn a commission at no extra cost to you. '
            'This helps support our price tracking and comparison service.</em></p>'
            '</div>'
        )
        
        # Add schema markup
        if content.get('schema_markup'):
            import json
            html_parts.append(
                f'<script type="application/ld+json">'
                f'{json.dumps(content["schema_markup"], indent=2)}'
                f'</script>'
            )
        
        return '\n\n'.join(html_parts)
    
    async def update_price_tables(self, product_sku: str) -> bool:
        """
        Update price comparison tables in existing posts
        
        Args:
            product_sku: Product SKU to update
            
        Returns:
            True if successful
        """
        # Find posts containing this product
        # Update price tables
        # This would query the database and update relevant posts
        logger.info(f"Price table update for {product_sku} would go here")
        return True
    
    async def bulk_publish(self, content_list: List[Dict], delay: int = 2) -> Dict[str, int]:
        """
        Publish multiple posts with rate limiting
        
        Args:
            content_list: List of content dictionaries
            delay: Seconds to wait between publishes
            
        Returns:
            Statistics dictionary
        """
        stats = {
            'successful': 0,
            'failed': 0,
            'updated': 0,
            'created': 0
        }
        
        for content in content_list:
            post_id = await self.publish_post(content)
            
            if post_id:
                stats['successful'] += 1
                # Check if it was an update or new post
                # This is simplified - would need to track before/after
            else:
                stats['failed'] += 1
            
            # Rate limiting
            await asyncio.sleep(delay)
        
        logger.info(f"Bulk publish complete: {stats}")
        return stats


# WordPress theme customization suggestions
RECOMMENDED_PLUGINS = """
Recommended WordPress Plugins for GearPulse:

1. **Rank Math SEO** - Better than Yoast for schema markup
2. **WP Rocket** - Caching for fast load times
3. **ShortPixel** - Image optimization
4. **Advanced Custom Fields** - For deal metadata
5. **TablePress** - For comparison tables
6. **Pretty Links** - Affiliate link management
7. **MonsterInsights** - Google Analytics integration
8. **WPForms** - Email capture forms
9. **Social Snap** - Social sharing buttons
10. **Amazon Auto Links** - If using Amazon affiliate

Custom Fields Needed:
- deal_price (number)
- deal_original_price (number)
- deal_discount (number)
- deal_retailer (text)
- deal_url (url)
- is_historical_low (checkbox)
- last_price_update (datetime)
"""


# Example usage
if __name__ == "__main__":
    import asyncio
    
    config = {
        'wordpress_url': 'https://gearpulse.io',
        'wordpress_username': 'admin',
        'wordpress_app_password': 'your-app-password'
    }
    
    publisher = WordPressPublisher(config)
    
    # Example content
    test_content = {
        'title': 'Test Post from Automation',
        'content': '<p>This is automated content.</p>',
        'excerpt': 'Test excerpt',
        'category': 'Test',
        'tags': ['automation', 'test'],
        'slug': 'test-automated-post'
    }
    
    async def test():
        post_id = await publisher.publish_post(test_content, status='draft')
        print(f"Created post ID: {post_id}")
    
    asyncio.run(test())
