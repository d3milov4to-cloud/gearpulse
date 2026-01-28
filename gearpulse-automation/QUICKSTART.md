# 🚀 GearPulse - Quick Start Guide

**Get your automated photography gear comparison site running in under 2 hours!**

## ⚡ Express Setup (Fastest Path to Revenue)

### Prerequisites (15 minutes)
1. ✅ DigitalOcean account with payment method
2. ✅ Domain name purchased
3. ✅ OpenAI API key ($20 credit to start)
4. ✅ ScraperAPI account (free trial available)

### Step 1: Deploy Server (5 minutes)

```bash
# Create DigitalOcean Droplet
# - Ubuntu 22.04
# - $24/mo plan (4GB RAM)
# - Add your SSH key

# SSH into server
ssh root@YOUR_DROPLET_IP

# Run one-command setup
curl -fsSL https://raw.githubusercontent.com/yourusername/gearpulse/main/scripts/setup_server.sh | bash

# Takes 10-15 minutes - go get coffee ☕
```

### Step 2: Configure Secrets (5 minutes)

```bash
# Edit environment file
nano /opt/gearpulse/.env

# Required minimum:
DATABASE_URL=postgresql://gearpulse_user:CHANGE_PASSWORD@localhost:5432/gearpulse
OPENAI_API_KEY=sk-proj-your-key-here
SCRAPERAPI_KEY=your-scraper-api-key
WORDPRESS_URL=https://yourdomain.com
WORDPRESS_USERNAME=admin
WORDPRESS_APP_PASSWORD=xxxx xxxx xxxx xxxx

# Save: Ctrl+X, Y, Enter
```

### Step 3: Point Domain (2 minutes)

In your domain registrar (Namecheap, Google Domains):
- Add A Record: `@` → `YOUR_DROPLET_IP`
- Add A Record: `www` → `YOUR_DROPLET_IP`

### Step 4: Start Services (3 minutes)

```bash
# Start WordPress
cd /opt/gearpulse
docker-compose up -d

# Initialize database
sudo su - gearpulse
cd /opt/gearpulse
source venv/bin/activate
python orchestrator.py --mode init
exit

# Setup SSL
certbot --nginx -d yourdomain.com -d www.yourdomain.com
```

### Step 5: WordPress Setup (5 minutes)

1. Visit: `https://yourdomain.com`
2. Complete WordPress installation
3. Install plugins:
   - Rank Math SEO
   - Advanced Custom Fields
4. Users → Profile → Create "Application Password"
5. Copy password to `/opt/gearpulse/.env`

### Step 6: Initial Data Load (30 minutes automated)

```bash
sudo su - gearpulse
cd /opt/gearpulse
source venv/bin/activate

# Start first scraping run
python orchestrator.py --mode daily &

# Monitor progress
tail -f /var/log/gearpulse/daily.log

# This will:
# - Scrape 500+ products from B&H Photo
# - Generate 10 comparison articles
# - Detect and publish deals
# - Takes ~30 minutes
```

### Step 7: Verify It's Working

```bash
# Check database has data
psql -U gearpulse_user -h localhost -d gearpulse
SELECT COUNT(*) FROM products;    -- Should show 500+
SELECT COUNT(*) FROM price_points; -- Should show 1000+
\q

# Check WordPress has posts
# Visit: https://yourdomain.com/wp-admin
# Should see published articles
```

## 🎯 First 24 Hours Action Plan

### Hour 1: Verify & Optimize
- [ ] Check 5 published articles for quality
- [ ] Set up Google Search Console
- [ ] Submit sitemap: `https://yourdomain.com/sitemap.xml`
- [ ] Test affiliate links work

### Hour 2-3: Apply for Affiliate Programs
- [ ] B&H Photo: https://www.bhphotovideo.com/find/affiliate.jsp
- [ ] Amazon Associates: https://affiliate-program.amazon.com
- [ ] Add IDs to `.env` when approved

### Hour 4-8: Content Review
- [ ] Read through generated articles
- [ ] Improve top 3 articles manually
- [ ] Add personal testing notes
- [ ] Upload better product images

### Hour 12-24: Marketing Setup
- [ ] Create social media accounts (Twitter, Reddit)
- [ ] Join photography subreddits
- [ ] Post first deal alert manually
- [ ] Set up Google Analytics

## 📊 Week 1 Checklist

**Day 1:**
- [x] Server deployed
- [x] First articles published
- [ ] Google Search Console verified
- [ ] Analytics tracking

**Day 2-3:**
- [ ] Monitor scraping logs
- [ ] Fix any errors
- [ ] Manually improve top 10 articles
- [ ] Create "About" page

**Day 4-5:**
- [ ] Submit to photography forums
- [ ] Post on Reddit (carefully - provide value)
- [ ] Share best deal on Twitter
- [ ] Email 5 photography blogs about site

**Day 6-7:**
- [ ] Check first analytics data
- [ ] Identify best-performing articles
- [ ] Create 5 more articles in top categories
- [ ] Set up email capture form

## 💰 Revenue Expectations

**Month 1:** $0-50
- Focus on content quality
- Build traffic foundation
- Get affiliate approvals

**Month 2:** $100-300
- Organic traffic starts
- First affiliate sales
- Deal alerts gaining traction

**Month 3:** $500-1,200
- SEO momentum building
- Email list growing
- Consistent daily sales

**Month 6:** $3,000-5,000
- Established traffic
- Multiple revenue streams
- Can hire VA for help

**Month 12:** $8,000-12,000
- Authority site status
- Display ad approval
- Potentially passive income

## 🎓 Learning Resources

### Essential Reading (Do These First)
1. **Affiliate Marketing 101**
   - [Income School Project 24](https://incomeschool.com)
   - [Smart Passive Income Podcast](https://smartpassiveincome.com)

2. **SEO Basics**
   - [Ahrefs Blog](https://ahrefs.com/blog)
   - [Backlinko SEO Training](https://backlinko.com)

3. **Photography Gear Knowledge**
   - [DPReview](https://dpreview.com)
   - [PetaPixel](https://petapixel.com)
   - Join r/photography, r/cameras

### Tools You'll Need

**Free:**
- Google Search Console
- Google Analytics
- Ubersuggest (basic plan)
- Canva (for images)

**Paid (When Revenue Hits $1k/mo):**
- Ahrefs ($99/mo) - Keyword research
- Grammarly Premium ($12/mo)
- Jasper AI ($49/mo) - Supplement GPT-4

## 🔧 Common First-Week Issues

### "Scrapers Failed"
```bash
# Check ScraperAPI quota
curl https://api.scraperapi.com/account?api_key=YOUR_KEY

# If exhausted, upgrade plan or add delay
nano /opt/gearpulse/.env
# Change: DELAY_BETWEEN_REQUESTS=5
```

### "No Traffic Yet"
- **Normal!** Takes 2-4 weeks for Google to index
- Focus on quality over quantity
- Submit sitemap manually
- Share on social media carefully

### "Articles Look Generic"
- **Expected** - AI generates base content
- Add personal touches:
  - "I've used this camera..."
  - Real-world examples
  - Specific use cases
- Update top 20% manually

### "Affiliate Links Not Working"
```bash
# Test link manually
curl -I "YOUR_AFFILIATE_LINK"

# Should redirect to retailer
# If not, check:
# 1. Affiliate ID correct in .env
# 2. Account approved
# 3. Link format matches program rules
```

## 🎯 Success Metrics to Track

**Week 1:**
- Articles published: 20+
- Products in database: 500+
- No scraping errors

**Week 2:**
- First organic visitor
- First indexing in Google
- First affiliate click

**Month 1:**
- 50+ articles
- 100+ daily pageviews
- First commission earned

**Month 3:**
- 200+ articles
- 1,000+ daily pageviews
- $500+ monthly revenue

## 🆘 Get Help

**Common Questions:**
- Check [DEPLOYMENT.md](DEPLOYMENT.md) for detailed guides
- Review [README.md](README.md) for architecture
- Check logs: `/var/log/gearpulse/*.log`

**Still Stuck?**
- GitHub Issues
- Discord Community (coming soon)
- Email: support@gearpulse.io

## 🚀 Next Steps After Setup

Once site is running smoothly:

1. **Add More Retailers**
   - Implement Adorama scraper
   - Add Amazon scraper
   - Include B&H used gear (KEH)

2. **Expand Content**
   - Video reviews (embed YouTube)
   - Comparison videos
   - Photography tutorials

3. **Build Community**
   - Facebook group
   - Discord server
   - Weekly newsletter

4. **Advanced Features**
   - Price drop alerts via SMS
   - Mobile app
   - Premium membership

## 💡 Pro Tips

1. **Quality > Quantity**
   - Better to have 50 excellent articles than 500 mediocre ones
   - Google rewards depth and usefulness

2. **Focus on Intent**
   - Target "buy now" keywords
   - "best price for X"
   - "X vs Y comparison"
   - "where to buy X"

3. **Build Trust**
   - Be honest about pros AND cons
   - Update prices regularly
   - Disclose affiliate relationships
   - Actually test products when possible

4. **Diversify Revenue**
   - Affiliate sales
   - Display ads (after traffic threshold)
   - Sponsored reviews
   - Email sponsorships
   - Don't rely on one source

5. **Automate, Then Optimize**
   - Let automation run
   - Identify what works
   - Manually improve winners
   - 80/20 rule applies

---

**Ready to build a real business?**

The automation handles the heavy lifting. Your job is to:
- Ensure quality
- Build relationships
- Provide value
- Stay consistent

You got this! 🎉

---

**Version:** 1.0.0  
**Last Updated:** January 2026  
**Questions?** Open an issue on GitHub
