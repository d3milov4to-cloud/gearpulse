# GearPulse.io - Complete Deployment Guide

## 📋 Table of Contents

1. [Pre-Deployment Checklist](#pre-deployment-checklist)
2. [DigitalOcean Droplet Setup](#digitalocean-droplet-setup)
3. [Domain Configuration](#domain-configuration)
4. [Initial Server Setup](#initial-server-setup)
5. [Application Deployment](#application-deployment)
6. [WordPress Configuration](#wordpress-configuration)
7. [API Keys Setup](#api-keys-setup)
8. [Testing & Verification](#testing--verification)
9. [Going Live](#going-live)
10. [Maintenance & Monitoring](#maintenance--monitoring)

---

## 🎯 Pre-Deployment Checklist

Before starting, ensure you have:

### Required Accounts & Services

- [ ] **DigitalOcean Account** - Sign up at digitalocean.com
- [ ] **Domain Name** - Purchase from Namecheap, Google Domains, etc.
- [ ] **OpenAI API Account** - platform.openai.com (for content generation)
- [ ] **ScraperAPI Account** - scraperapi.com (for web scraping)
- [ ] **Affiliate Programs**:
  - [ ] B&H Photo Affiliate - bhphotovideo.com/find/affiliate.jsp
  - [ ] Amazon Associates - affiliate-program.amazon.com
  - [ ] Adorama Affiliate - adorama.com (apply via email)

### Budget Estimate

**Monthly Costs:**
- DigitalOcean Droplet: $24/month (4GB RAM, 2 vCPU)
- Domain: $12/year (~$1/month)
- ScraperAPI: $49/month (100k requests)
- OpenAI API: ~$50-100/month (for GPT-4 content generation)
- **Total: ~$125-150/month**

**Optional:**
- Email service (SendGrid): $15/month
- CDN (Cloudflare Pro): $20/month
- Backups: $4-6/month

---

## 🚀 DigitalOcean Droplet Setup

### Step 1: Create Droplet

1. Log into DigitalOcean
2. Click "Create" → "Droplets"
3. **Choose Configuration:**
   - **Image:** Ubuntu 22.04 LTS
   - **Plan:** Basic
   - **CPU Options:** Regular (Disk type: SSD)
   - **Size:** $24/mo - 4GB RAM / 2 vCPUs / 80GB SSD
   - **Datacenter:** Choose closest to your target audience
     - US East (New York) for US traffic
     - US West (San Francisco) for global
   - **Authentication:** SSH keys (HIGHLY RECOMMENDED)
   - **Hostname:** gearpulse-production

4. Click "Create Droplet"
5. Note your droplet's IP address

### Step 2: Initial SSH Connection

```bash
# From your local machine
ssh root@YOUR_DROPLET_IP

# First login will ask to verify fingerprint - type 'yes'
```

---

## 🌐 Domain Configuration

### Configure DNS Records

In your domain registrar (Namecheap, Google Domains, etc.):

1. Add **A Record**:
   - Host: `@`
   - Value: `YOUR_DROPLET_IP`
   - TTL: Automatic

2. Add **A Record** for www:
   - Host: `www`
   - Value: `YOUR_DROPLET_IP`
   - TTL: Automatic

3. Optional - Add **CNAME** for subdomains:
   - Host: `api`
   - Value: `yourdomain.com`

**Wait 10-30 minutes for DNS propagation**

Verify with: `dig yourdomain.com` or `nslookup yourdomain.com`

---

## ⚙️ Initial Server Setup

### Step 1: Run Automated Setup Script

```bash
# Still connected via SSH as root

# Download setup script
curl -O https://raw.githubusercontent.com/yourusername/gearpulse-automation/main/scripts/setup_server.sh

# Make executable
chmod +x setup_server.sh

# Run setup
./setup_server.sh

# This takes 10-15 minutes
# Grab a coffee ☕
```

### Step 2: Secure SSH Access

```bash
# Edit SSH config
nano /etc/ssh/sshd_config

# Change these lines:
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes

# Save (Ctrl+X, Y, Enter)

# Restart SSH
systemctl restart sshd
```

### Step 3: Create Non-Root User (if not done by script)

```bash
adduser deployer
usermod -aG sudo deployer

# Copy SSH keys
mkdir -p /home/deployer/.ssh
cp /root/.ssh/authorized_keys /home/deployer/.ssh/
chown -R deployer:deployer /home/deployer/.ssh
chmod 700 /home/deployer/.ssh
chmod 600 /home/deployer/.ssh/authorized_keys

# Test login from another terminal before logging out!
# ssh deployer@YOUR_DROPLET_IP
```

---

## 📦 Application Deployment

### Step 1: Upload Application Code

**Option A: Git Clone (Recommended)**

```bash
# SSH as deployer user
ssh deployer@YOUR_DROPLET_IP

# Switch to application directory
cd /opt/gearpulse

# Clone repository
sudo git clone https://github.com/yourusername/gearpulse-automation.git .
sudo chown -R gearpulse:gearpulse /opt/gearpulse
```

**Option B: SCP Upload**

```bash
# From your local machine
scp -r ./gearpulse-automation/* deployer@YOUR_DROPLET_IP:/tmp/gearpulse/

# On server
ssh deployer@YOUR_DROPLET_IP
sudo mv /tmp/gearpulse/* /opt/gearpulse/
sudo chown -R gearpulse:gearpulse /opt/gearpulse
```

### Step 2: Configure Environment

```bash
# Copy and edit .env file
cd /opt/gearpulse
sudo cp .env.example .env
sudo nano .env

# Fill in ALL required values:
# - Database password
# - OpenAI API key
# - ScraperAPI key
# - WordPress credentials
# - Affiliate IDs

# Save (Ctrl+X, Y, Enter)

# Set proper permissions
sudo chown gearpulse:gearpulse .env
sudo chmod 600 .env
```

### Step 3: Initialize Database

```bash
# Switch to gearpulse user
sudo su - gearpulse

# Activate virtual environment
source /opt/gearpulse/venv/bin/activate

# Initialize database tables
python orchestrator.py --mode init

# Verify database
psql -U gearpulse_user -d gearpulse -h localhost
# Type: \dt to see tables
# Type: \q to quit

# Exit gearpulse user
exit
```

---

## 📝 WordPress Configuration

### Step 1: Start WordPress & MySQL

```bash
cd /opt/gearpulse
sudo docker-compose up -d

# Check if containers are running
sudo docker ps

# You should see:
# - gearpulse_wordpress
# - gearpulse_mysql
```

### Step 2: Complete WordPress Installation

1. Open browser: `http://YOUR_DROPLET_IP:8080`
2. Choose language → Continue
3. Fill in site details:
   - **Site Title:** GearPulse - Photography Gear Price Comparison
   - **Username:** admin (or your choice)
   - **Password:** Generate strong password
   - **Email:** your-email@domain.com
4. Click "Install WordPress"
5. Log in to WordPress admin

### Step 3: Install Required Plugins

Navigate to: Plugins → Add New

**Install & Activate:**
1. **Rank Math SEO** - For advanced SEO
2. **WP Rocket** - Caching (paid but worth it)
3. **ShortPixel** - Image optimization
4. **Advanced Custom Fields** - For deal metadata
5. **Classic Editor** - Easier content editing
6. **Code Snippets** - For custom functions

### Step 4: Configure WordPress for API Access

1. Go to: Users → Your Profile
2. Scroll to "Application Passwords"
3. Enter name: "GearPulse Automation"
4. Click "Add New Application Password"
5. **SAVE THIS PASSWORD** - copy to your .env file

### Step 5: Create Custom Fields

Using ACF, create field group "Deal Information":
- **Field Name:** deal_price (Number)
- **Field Name:** deal_original_price (Number)
- **Field Name:** deal_discount (Number)
- **Field Name:** deal_retailer (Text)
- **Field Name:** deal_url (URL)
- **Field Name:** is_historical_low (True/False)
- **Location:** Post Type = Post, Category = Deals

---

## 🔑 API Keys Setup

### OpenAI API

1. Go to: https://platform.openai.com/api-keys
2. Create account / Sign in
3. Add payment method (required for GPT-4)
4. Click "Create new secret key"
5. Name: "GearPulse Production"
6. Copy key → Add to `.env` as `OPENAI_API_KEY`

**Set Usage Limits:**
- Go to: Usage limits
- Set monthly budget: $100-150
- This prevents runaway costs

### ScraperAPI

1. Go to: https://www.scraperapi.com/signup
2. Create account
3. Choose plan: $49/mo (100k requests)
4. Copy API key from dashboard
5. Add to `.env` as `SCRAPERAPI_KEY`

### Affiliate Programs

**B&H Photo:**
1. Apply: https://www.bhphotovideo.com/find/affiliate.jsp
2. Wait for approval (1-3 business days)
3. Get affiliate ID from dashboard
4. Add to `.env` as `BH_AFFILIATE_ID`

**Amazon Associates:**
1. Apply: https://affiliate-program.amazon.com/
2. Provide tax information
3. Wait for approval
4. Get associate tag: yourtaghere-20
5. Add to `.env` as `AMAZON_ASSOCIATE_TAG`

---

## 🧪 Testing & Verification

### Step 1: Test Scraper

```bash
sudo su - gearpulse
cd /opt/gearpulse
source venv/bin/activate

# Test single product scrape
python -c "
import asyncio
from scrapers.bhphoto import BHPhotoScraper
from scrapers.base import get_db_session

config = {
    'scraperapi_key': 'YOUR_KEY_HERE',
    'database_url': 'postgresql://gearpulse_user:password@localhost/gearpulse',
    'bh_affiliate_id': 'YOUR_ID'
}

session = get_db_session(config['database_url'])
scraper = BHPhotoScraper(session, config)

# Test URL - replace with actual product URL
url = 'https://www.bhphotovideo.com/c/product/1394217-REG/sony_ilce7m3_b_alpha_a7_iii_mirrorless.html'

async def test():
    data = await scraper.scrape_product(url)
    print(data)

asyncio.run(test())
"

# Should print product data
```

### Step 2: Test Content Generation

```bash
# Test AI content generation
python -c "
import asyncio
from content.generator import ContentGenerator
from scrapers.base import get_db_session

session = get_db_session('postgresql://gearpulse_user:password@localhost/gearpulse')
generator = ContentGenerator(session, 'YOUR_OPENAI_KEY')

# This would need a product in database first
# Run after initial scraping
"
```

### Step 3: Test WordPress Publishing

```bash
# Test WordPress API connection
curl -X POST \
  https://yourdomain.com/wp-json/wp/v2/posts \
  -H 'Authorization: Basic BASE64_ENCODED_CREDENTIALS' \
  -H 'Content-Type: application/json' \
  -d '{
    "title": "Test Post from API",
    "content": "This is a test",
    "status": "draft"
  }'

# Should return JSON with post ID
```

---

## 🎉 Going Live

### Step 1: SSL Certificate

```bash
# Make sure DNS is pointing to your server first!

# Run Certbot
sudo certbot --nginx -d yourdomain.com -d www.yourdomain.com

# Follow prompts:
# - Enter email
# - Agree to terms
# - Choose redirect HTTP to HTTPS (2)

# Certificate auto-renews every 90 days
```

### Step 2: Update WordPress Site URL

```bash
# Connect to MySQL
sudo docker exec -it gearpulse_mysql mysql -u root -p

# Enter root password from docker-compose.yml

USE wordpress;

UPDATE wp_options 
SET option_value = 'https://yourdomain.com' 
WHERE option_name = 'siteurl';

UPDATE wp_options 
SET option_value = 'https://yourdomain.com' 
WHERE option_name = 'home';

exit;
```

### Step 3: Initial Data Seeding

```bash
sudo su - gearpulse
cd /opt/gearpulse
source venv/bin/activate

# Run initial scraping (takes 2-3 hours)
python orchestrator.py --mode daily

# Monitor progress
tail -f /var/log/gearpulse/daily.log
```

### Step 4: Verify Cron Jobs

```bash
# Check cron is running
sudo -u gearpulse crontab -l

# Should see all scheduled jobs
```

---

## 📊 Maintenance & Monitoring

### Daily Checks

```bash
# Check logs for errors
tail -f /var/log/gearpulse/*.log

# Check disk space
df -h

# Check database size
sudo -u postgres psql -c "
SELECT pg_size_pretty(pg_database_size('gearpulse'));"
```

### Weekly Tasks

1. **Review Deal Performance**
   - Check which deals got clicks
   - Adjust threshold if needed

2. **Content Quality Check**
   - Review 5-10 recent articles
   - Update templates if needed

3. **Database Backup Verification**
   ```bash
   ls -lh /var/backups/gearpulse/
   # Should see daily backups
   ```

### Monthly Tasks

1. **Update Dependencies**
   ```bash
   sudo apt update && sudo apt upgrade
   pip install --upgrade -r requirements.txt
   ```

2. **Review Analytics**
   - Top performing pages
   - Traffic sources
   - Conversion rates

3. **Financial Review**
   - Affiliate earnings
   - Operating costs
   - ROI analysis

### Monitoring Tools

**Netdata Dashboard:**
- Access: `http://YOUR_IP:19999`
- Real-time system metrics

**WordPress Admin:**
- Access: `https://yourdomain.com/wp-admin`
- Content performance

**Database:**
```bash
# Connect to check data
sudo -u postgres psql gearpulse

# Useful queries:
SELECT COUNT(*) FROM products;
SELECT COUNT(*) FROM price_points;
SELECT retailer, COUNT(*) FROM price_points GROUP BY retailer;
```

---

## 🆘 Troubleshooting

### Scrapers Not Working

```bash
# Check logs
tail -f /var/log/gearpulse/scrape.log

# Common issues:
# 1. ScraperAPI quota exceeded
# 2. IP blocked by retailer
# 3. Website structure changed

# Test manually:
curl -x "http://scraperapi:YOUR_KEY@proxy-server.scraperapi.com:8001" \
  "https://www.bhphotovideo.com"
```

### WordPress Not Accessible

```bash
# Check Docker containers
sudo docker ps -a

# Restart if needed
cd /opt/gearpulse
sudo docker-compose restart

# Check nginx
sudo systemctl status nginx
sudo nginx -t
```

### Database Connection Issues

```bash
# Check PostgreSQL
sudo systemctl status postgresql

# Test connection
psql -U gearpulse_user -d gearpulse -h localhost

# Check connections
sudo -u postgres psql -c "
SELECT * FROM pg_stat_activity WHERE datname='gearpulse';"
```

---

## 💰 Revenue Optimization Tips

1. **Focus on High-Commission Products**
   - B&H Photo: 12-15%
   - Avoid Amazon: 4-8% (unless exclusive)

2. **Optimize for "Ready to Buy" Keywords**
   - "Canon R5 price comparison"
   - "best deal on Sony A7 IV"
   - "where to buy [product] cheap"

3. **Price Drop Alerts**
   - Email subscribers immediately
   - Post to social media
   - Creates urgency

4. **Build Email List**
   - Offer price drop alerts
   - Weekly deal roundups
   - 10-15% conversion typical

5. **A/B Testing**
   - Button placement
   - Affiliate link text
   - Product recommendations

---

## 📈 Scaling Strategy

**Month 1-3: Foundation**
- 500 products
- 50 articles
- Focus on quality

**Month 4-6: Growth**
- 1,500 products
- 200 articles
- Add more retailers
- Start email marketing

**Month 7-12: Scale**
- 5,000+ products
- 500+ articles
- Multiple niches
- Display ads (Mediavine/AdThrive)
- Consider hiring VA for quality control

**Year 2+:**
- Expand to video gear, audio equipment
- White-label solution for other niches
- Premium membership features
- API access for price data

---

## 📞 Support Resources

- **DigitalOcean Docs:** docs.digitalocean.com
- **WordPress Codex:** wordpress.org/support
- **ScraperAPI Docs:** docs.scraperapi.com
- **OpenAI API Docs:** platform.openai.com/docs

**Questions?** Check the GitHub issues or community forum.

---

**Last Updated:** January 2026  
**Version:** 1.0.0
