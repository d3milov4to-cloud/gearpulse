# GearPulse.io - Project Structure

```
gearpulse-automation/
├── README.md                      # Main project documentation
├── QUICKSTART.md                  # Fast deployment guide
├── DEPLOYMENT.md                  # Detailed deployment instructions
├── requirements.txt               # Python dependencies
├── .env.example                   # Environment template
├── .gitignore                     # Git ignore rules
│
├── orchestrator.py                # Main automation controller
│
├── scripts/
│   ├── setup_server.sh           # DigitalOcean server setup
│   ├── init_database.py          # Database initialization
│   ├── backup_database.sh        # Database backup script
│   └── restore_database.sh       # Database restore script
│
├── scrapers/
│   ├── __init__.py
│   ├── base.py                   # Base scraper classes & DB models
│   ├── bhphoto.py                # B&H Photo scraper
│   ├── adorama.py                # Adorama scraper (TODO)
│   ├── amazon.py                 # Amazon scraper (TODO)
│   ├── deal_detector.py          # Deal detection algorithm
│   └── proxy_manager.py          # Proxy rotation management (TODO)
│
├── content/
│   ├── __init__.py
│   ├── generator.py              # AI content generation
│   ├── wordpress_publisher.py    # WordPress REST API client
│   ├── templates/                # Content templates
│   │   ├── comparison.jinja2
│   │   ├── versus.jinja2
│   │   ├── deal_alert.jinja2
│   │   └── buying_guide.jinja2
│   └── schema/                   # Schema.org markup templates
│       ├── product.json
│       └── comparison.json
│
├── api/
│   ├── __init__.py
│   ├── main.py                   # FastAPI app (optional)
│   ├── routes/
│   │   ├── products.py
│   │   ├── deals.py
│   │   └── prices.py
│   └── models.py                 # Pydantic models
│
├── analytics/
│   ├── __init__.py
│   ├── traffic_analyzer.py       # Google Analytics integration
│   ├── performance_tracker.py    # Content performance metrics
│   └── revenue_reporter.py       # Affiliate revenue tracking
│
├── notifications/
│   ├── __init__.py
│   ├── email_sender.py           # Email notifications (SendGrid)
│   ├── twitter_poster.py         # Twitter/X integration
│   └── reddit_poster.py          # Reddit integration
│
├── tests/
│   ├── __init__.py
│   ├── test_scrapers.py
│   ├── test_content_generation.py
│   ├── test_deal_detection.py
│   └── fixtures/
│       └── sample_products.json
│
├── docker/
│   ├── docker-compose.yml        # WordPress + MySQL containers
│   ├── Dockerfile.api            # API container (optional)
│   └── nginx/
│       └── default.conf          # Nginx configuration
│
├── docs/
│   ├── ARCHITECTURE.md           # System architecture
│   ├── API.md                    # API documentation
│   ├── CONTRIBUTING.md           # Contribution guidelines
│   ├── CHANGELOG.md              # Version history
│   └── troubleshooting/
│       ├── scrapers.md
│       ├── wordpress.md
│       └── database.md
│
└── utils/
    ├── __init__.py
    ├── logger.py                 # Centralized logging
    ├── cache.py                  # Redis caching utilities
    └── validators.py             # Data validation helpers
```

## File Purposes

### Core Application Files

**orchestrator.py**
- Main entry point for all automation
- Coordinates scraping, content generation, publishing
- Handles scheduling and error recovery
- CLI interface for different modes (daily, deals, scrape, etc.)

**scrapers/base.py**
- Abstract base scraper class
- SQLAlchemy database models (Product, PricePoint, ScrapingJob)
- Common scraping utilities (fetch_page, parse_html, etc.)
- Retry logic and error handling

**scrapers/bhphoto.py**
- B&H Photo Video specific scraper
- Product discovery from category pages
- Price extraction and tracking
- Affiliate URL generation

**scrapers/deal_detector.py**
- Intelligent deal detection algorithm
- Historical price analysis
- Deal quality assessment (excellent, good, fair)
- Price trend calculations

**content/generator.py**
- GPT-4 powered content generation
- Article types: comparison, vs, deal alerts, buying guides
- Schema.org markup generation
- SEO metadata creation

**content/wordpress_publisher.py**
- WordPress REST API client
- Automated post publishing
- Category and tag management
- Featured image uploads
- Custom field population

### Configuration Files

**.env.example**
- Template for environment variables
- API keys, database credentials
- Feature flags and settings
- Copy to `.env` and customize

**requirements.txt**
- All Python package dependencies
- Pinned versions for reproducibility
- Organized by category

**docker-compose.yml**
- WordPress and MySQL containers
- Volume management
- Network configuration

### Documentation

**README.md**
- Project overview and features
- Architecture diagram
- Revenue projections
- Getting started links

**QUICKSTART.md**
- Fast-track deployment guide
- First 24 hours action plan
- Common troubleshooting
- Success metrics

**DEPLOYMENT.md**
- Complete step-by-step deployment
- DigitalOcean setup
- SSL configuration
- WordPress customization
- Maintenance procedures

### Scripts

**scripts/setup_server.sh**
- Automated Ubuntu server setup
- Installs all dependencies
- Configures PostgreSQL, Docker, Nginx
- Sets up firewall and security
- Creates directory structure
- Configures cron jobs

## Data Flow

```
┌─────────────────────────────────────────────────────────┐
│                    SCRAPING LAYER                        │
├─────────────────────────────────────────────────────────┤
│  Retailers → Scrapers → Database (PostgreSQL)           │
│  - B&H Photo                                            │
│  - Adorama         ┌──────────┐                        │
│  - Amazon     ────▶│ Products │                        │
│  - KEH Camera      │ Prices   │                        │
│                    │ Jobs     │                        │
│                    └──────────┘                        │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                   ANALYSIS LAYER                         │
├─────────────────────────────────────────────────────────┤
│  Deal Detector → Identifies price drops & deals         │
│  Price Analyzer → Calculates trends & statistics        │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                  CONTENT LAYER                           │
├─────────────────────────────────────────────────────────┤
│  AI Generator (GPT-4) → Creates articles                │
│  - Comparison pages                                     │
│  - VS articles                                          │
│  - Deal alerts                                          │
│  - Buying guides                                        │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                 PUBLISHING LAYER                         │
├─────────────────────────────────────────────────────────┤
│  WordPress Publisher → Posts to site                    │
│  Email Sender → Notifies subscribers                    │
│  Social Media → Twitter, Reddit posts                   │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                    USER TRAFFIC                          │
├─────────────────────────────────────────────────────────┤
│  Organic Search → Affiliate Clicks → Revenue            │
└─────────────────────────────────────────────────────────┘
```

## Automation Schedule

```
Daily (2 AM):
- Full scraping run (all retailers)
- Content generation (10 new articles)
- Update existing price tables
- Deal detection and publishing
- Database cleanup

Every 6 Hours:
- Quick price update (priority products)
- Check for major price changes

Hourly:
- Deal detection
- Price drop alerts
- Social media posting

Weekly (Sunday 3 AM):
- Database optimization
- Link validation
- Performance audit
- Backup verification

Monthly (1st, 4 AM):
- Generate buying guides
- Category analysis
- Revenue reporting
- SEO audit
```

## Technology Stack

**Backend:**
- Python 3.11
- FastAPI (optional API)
- SQLAlchemy (ORM)
- PostgreSQL (database)
- Redis (caching - optional)

**Scraping:**
- Scrapy
- BeautifulSoup4
- Selenium (JS-heavy sites)
- ScraperAPI (proxy rotation)

**AI/Content:**
- OpenAI GPT-4
- Anthropic Claude (optional)
- Jinja2 (templates)

**CMS:**
- WordPress 6.x
- MySQL 8.0
- Docker containers

**Infrastructure:**
- DigitalOcean (Ubuntu 22.04)
- Nginx (reverse proxy)
- Certbot (SSL)
- Docker & Docker Compose

**Monitoring:**
- Netdata (system metrics)
- Sentry (error tracking - optional)
- Google Analytics (traffic)

## Development Workflow

```bash
# Local development
git clone <repo>
cd gearpulse-automation
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with test credentials

# Run tests
pytest tests/

# Test scrapers
python -m scrapers.bhphoto

# Test content generation
python -m content.generator

# Deploy to production
git push origin main
ssh deployer@production
cd /opt/gearpulse
git pull
sudo systemctl restart gearpulse-api
```

## Security Considerations

1. **Environment Variables**
   - Never commit `.env` to git
   - Use strong database passwords
   - Rotate API keys regularly

2. **Server Security**
   - SSH key authentication only
   - Firewall enabled (UFW)
   - Fail2ban for brute force protection
   - Regular security updates

3. **WordPress Security**
   - Strong admin passwords
   - Limited login attempts
   - Regular plugin updates
   - Disable XML-RPC if not needed

4. **API Security**
   - Rate limiting
   - API key authentication
   - HTTPS only
   - Input validation

## Scaling Considerations

**0-1k Products:**
- Single droplet sufficient
- Current architecture works

**1k-10k Products:**
- Upgrade to 8GB RAM droplet
- Add Redis caching
- Consider CDN (Cloudflare)

**10k+ Products:**
- Database replication
- Separate scraping servers
- Load balancer
- Object storage (S3) for images

## Cost Breakdown

**Fixed Monthly Costs:**
- DigitalOcean: $24
- ScraperAPI: $49
- Domain: $1
- **Subtotal: $74**

**Variable Monthly Costs:**
- OpenAI API: $50-150 (depends on content volume)
- SendGrid: $0-15 (free up to 100 emails/day)
- CDN: $0-20 (optional)
- **Subtotal: $50-185**

**Total: $125-260/month**

**Break-even at ~$300-400/month revenue**

## Future Enhancements

**Phase 2 (Months 4-6):**
- [ ] Mobile app (React Native)
- [ ] Price prediction ML model
- [ ] Video content integration
- [ ] Multi-language support

**Phase 3 (Months 7-12):**
- [ ] White-label solution
- [ ] API marketplace
- [ ] Premium memberships
- [ ] Affiliate network

**Phase 4 (Year 2+):**
- [ ] Expand to other niches
- [ ] Franchise model
- [ ] Enterprise solutions
- [ ] Acquisition target
