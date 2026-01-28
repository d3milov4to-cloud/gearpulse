#!/bin/bash

################################################################################
# GearPulse.io - DigitalOcean Server Setup Script
# 
# This script sets up a complete production environment on Ubuntu 22.04
# for the automated photography gear comparison platform
#
# Usage: ./setup_server.sh
################################################################################

set -e  # Exit on error

echo "=================================="
echo "GearPulse Server Setup"
echo "=================================="

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Helper functions
print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_info() {
    echo -e "${YELLOW}→ $1${NC}"
}

# Check if running as root
if [ "$EUID" -ne 0 ]; then 
    print_error "Please run as root (use sudo)"
    exit 1
fi

print_info "Starting server setup..."

################################################################################
# 1. System Update and Basic Security
################################################################################

print_info "Step 1: Updating system packages..."
apt-get update -y
apt-get upgrade -y
print_success "System updated"

print_info "Setting up firewall..."
ufw --force enable
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp    # SSH
ufw allow 80/tcp    # HTTP
ufw allow 443/tcp   # HTTPS
ufw allow 5432/tcp  # PostgreSQL (optional, for remote access)
print_success "Firewall configured"

################################################################################
# 2. Install Core Dependencies
################################################################################

print_info "Step 2: Installing core dependencies..."

# Python 3.11
apt-get install -y software-properties-common
add-apt-repository -y ppa:deadsnakes/ppa
apt-get update -y
apt-get install -y python3.11 python3.11-venv python3.11-dev python3-pip

# Build tools
apt-get install -y build-essential git curl wget unzip

# System libraries
apt-get install -y \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    libjpeg-dev \
    zlib1g-dev \
    libxml2-dev \
    libxslt1-dev

print_success "Core dependencies installed"

################################################################################
# 3. Install and Configure PostgreSQL
################################################################################

print_info "Step 3: Setting up PostgreSQL..."

apt-get install -y postgresql postgresql-contrib

# Start PostgreSQL
systemctl start postgresql
systemctl enable postgresql

# Create database and user
sudo -u postgres psql <<EOF
CREATE DATABASE gearpulse;
CREATE USER gearpulse_user WITH PASSWORD 'CHANGE_THIS_PASSWORD';
ALTER ROLE gearpulse_user SET client_encoding TO 'utf8';
ALTER ROLE gearpulse_user SET default_transaction_isolation TO 'read committed';
ALTER ROLE gearpulse_user SET timezone TO 'UTC';
GRANT ALL PRIVILEGES ON DATABASE gearpulse TO gearpulse_user;
\q
EOF

print_success "PostgreSQL configured"

################################################################################
# 4. Install Docker (for WordPress)
################################################################################

print_info "Step 4: Installing Docker..."

# Remove old versions
apt-get remove -y docker docker-engine docker.io containerd runc || true

# Install dependencies
apt-get install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# Add Docker's official GPG key
mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg

# Set up repository
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null

# Install Docker
apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Start Docker
systemctl start docker
systemctl enable docker

print_success "Docker installed"

################################################################################
# 5. Install Nginx
################################################################################

print_info "Step 5: Installing Nginx..."

apt-get install -y nginx

# Stop default Nginx for now (we'll configure it later)
systemctl stop nginx

print_success "Nginx installed"

################################################################################
# 6. Create Application Directory Structure
################################################################################

print_info "Step 6: Creating application directories..."

mkdir -p /opt/gearpulse
mkdir -p /var/log/gearpulse
mkdir -p /var/backups/gearpulse

# Create dedicated user
useradd -r -s /bin/bash -d /opt/gearpulse gearpulse || true
chown -R gearpulse:gearpulse /opt/gearpulse
chown -R gearpulse:gearpulse /var/log/gearpulse

print_success "Directory structure created"

################################################################################
# 7. Install Python Dependencies
################################################################################

print_info "Step 7: Setting up Python environment..."

cd /opt/gearpulse

# Create virtual environment
sudo -u gearpulse python3.11 -m venv venv

# Activate and install packages
sudo -u gearpulse /opt/gearpulse/venv/bin/pip install --upgrade pip

# Install core packages
sudo -u gearpulse /opt/gearpulse/venv/bin/pip install \
    scrapy \
    beautifulsoup4 \
    selenium \
    aiohttp \
    sqlalchemy \
    psycopg2-binary \
    openai \
    anthropic \
    fastapi \
    uvicorn \
    python-slugify \
    jinja2 \
    fake-useragent \
    backoff \
    lxml \
    Pillow \
    python-dotenv \
    requests

print_success "Python environment configured"

################################################################################
# 8. Setup Environment Variables
################################################################################

print_info "Step 8: Creating environment configuration..."

cat > /opt/gearpulse/.env <<'EOF'
# Database
DATABASE_URL=postgresql://gearpulse_user:CHANGE_THIS_PASSWORD@localhost:5432/gearpulse

# API Keys (REPLACE THESE)
OPENAI_API_KEY=your_openai_api_key_here
SCRAPERAPI_KEY=your_scraperapi_key_here

# WordPress
WORDPRESS_URL=https://yourdomain.com
WORDPRESS_USERNAME=admin
WORDPRESS_APP_PASSWORD=your_wordpress_app_password

# Affiliate IDs
BH_AFFILIATE_ID=your_bh_affiliate_id

# Notifications
EMAIL_ENABLED=false
TWITTER_ENABLED=false
REDDIT_ENABLED=false

# Scraping Settings
DELAY_BETWEEN_REQUESTS=2
CONCURRENT_SCRAPERS=3
EOF

chown gearpulse:gearpulse /opt/gearpulse/.env
chmod 600 /opt/gearpulse/.env

print_success "Environment file created (REMEMBER TO EDIT IT!)"

################################################################################
# 9. Setup Cron Jobs
################################################################################

print_info "Step 9: Configuring cron jobs..."

# Create crontab for gearpulse user
sudo -u gearpulse crontab -l > /tmp/gearpulse_cron 2>/dev/null || true

cat >> /tmp/gearpulse_cron <<'EOF'
# GearPulse Automation Schedule

# Daily full automation (2 AM)
0 2 * * * cd /opt/gearpulse && /opt/gearpulse/venv/bin/python orchestrator.py --mode daily >> /var/log/gearpulse/daily.log 2>&1

# 6-hour price scraping
0 */6 * * * cd /opt/gearpulse && /opt/gearpulse/venv/bin/python orchestrator.py --mode scrape >> /var/log/gearpulse/scrape.log 2>&1

# Hourly deal check
0 * * * * cd /opt/gearpulse && /opt/gearpulse/venv/bin/python orchestrator.py --mode deals >> /var/log/gearpulse/deals.log 2>&1

# Weekly maintenance (Sunday 3 AM)
0 3 * * 0 cd /opt/gearpulse && /opt/gearpulse/venv/bin/python orchestrator.py --mode weekly >> /var/log/gearpulse/weekly.log 2>&1

# Monthly buying guides (1st of month, 4 AM)
0 4 1 * * cd /opt/gearpulse && /opt/gearpulse/venv/bin/python orchestrator.py --mode guides >> /var/log/gearpulse/guides.log 2>&1

# Database backup (daily at 1 AM)
0 1 * * * pg_dump gearpulse | gzip > /var/backups/gearpulse/gearpulse_$(date +\%Y\%m\%d).sql.gz

# Clean old backups (keep 30 days)
0 5 * * * find /var/backups/gearpulse -name "*.sql.gz" -mtime +30 -delete
EOF

sudo -u gearpulse crontab /tmp/gearpulse_cron
rm /tmp/gearpulse_cron

print_success "Cron jobs configured"

################################################################################
# 10. Setup WordPress with Docker Compose
################################################################################

print_info "Step 10: Setting up WordPress..."

cat > /opt/gearpulse/docker-compose.yml <<'EOF'
version: '3.8'

services:
  wordpress:
    image: wordpress:latest
    container_name: gearpulse_wordpress
    restart: always
    ports:
      - "8080:80"
    environment:
      WORDPRESS_DB_HOST: host.docker.internal:3306
      WORDPRESS_DB_USER: wordpress
      WORDPRESS_DB_PASSWORD: CHANGE_THIS_PASSWORD
      WORDPRESS_DB_NAME: wordpress
    volumes:
      - wordpress_data:/var/www/html
    networks:
      - gearpulse

  mysql:
    image: mysql:8.0
    container_name: gearpulse_mysql
    restart: always
    environment:
      MYSQL_DATABASE: wordpress
      MYSQL_USER: wordpress
      MYSQL_PASSWORD: CHANGE_THIS_PASSWORD
      MYSQL_ROOT_PASSWORD: CHANGE_THIS_ROOT_PASSWORD
    volumes:
      - mysql_data:/var/lib/mysql
    networks:
      - gearpulse

volumes:
  wordpress_data:
  mysql_data:

networks:
  gearpulse:
    driver: bridge
EOF

chown gearpulse:gearpulse /opt/gearpulse/docker-compose.yml

print_success "WordPress Docker Compose file created"

################################################################################
# 11. Configure Nginx as Reverse Proxy
################################################################################

print_info "Step 11: Configuring Nginx..."

cat > /etc/nginx/sites-available/gearpulse <<'EOF'
server {
    listen 80;
    server_name yourdomain.com www.yourdomain.com;

    # Redirect to HTTPS (once SSL is setup)
    # return 301 https://$server_name$request_uri;

    # For now, proxy to WordPress
    location / {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Increase timeouts for large requests
        proxy_connect_timeout 600;
        proxy_send_timeout 600;
        proxy_read_timeout 600;
        send_timeout 600;
    }

    # API endpoint (if needed)
    location /api {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    # Static files caching
    location ~* \.(jpg|jpeg|png|gif|ico|css|js|webp)$ {
        proxy_pass http://localhost:8080;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    client_max_body_size 64M;
}
EOF

# Enable site
ln -sf /etc/nginx/sites-available/gearpulse /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test configuration
nginx -t

# Start Nginx
systemctl start nginx
systemctl enable nginx

print_success "Nginx configured"

################################################################################
# 12. Install Certbot for SSL (Optional)
################################################################################

print_info "Step 12: Installing Certbot for SSL..."

apt-get install -y certbot python3-certbot-nginx

print_success "Certbot installed (run 'certbot --nginx' after DNS is configured)"

################################################################################
# 13. Setup Log Rotation
################################################################################

print_info "Step 13: Configuring log rotation..."

cat > /etc/logrotate.d/gearpulse <<'EOF'
/var/log/gearpulse/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 0640 gearpulse gearpulse
    sharedscripts
    postrotate
        systemctl reload nginx > /dev/null 2>&1 || true
    endscript
}
EOF

print_success "Log rotation configured"

################################################################################
# 14. Create Systemd Service for FastAPI (Optional)
################################################################################

print_info "Step 14: Creating systemd service..."

cat > /etc/systemd/system/gearpulse-api.service <<'EOF'
[Unit]
Description=GearPulse FastAPI Service
After=network.target

[Service]
Type=simple
User=gearpulse
Group=gearpulse
WorkingDirectory=/opt/gearpulse
Environment="PATH=/opt/gearpulse/venv/bin"
EnvironmentFile=/opt/gearpulse/.env
ExecStart=/opt/gearpulse/venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000
Restart=always

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
# Don't start yet - needs code first
# systemctl enable gearpulse-api

print_success "Systemd service created"

################################################################################
# 15. Install Monitoring Tools
################################################################################

print_info "Step 15: Installing monitoring tools..."

# Install htop for system monitoring
apt-get install -y htop

# Install netdata for comprehensive monitoring
bash <(curl -Ss https://my-netdata.io/kickstart.sh) --dont-wait || true

print_success "Monitoring tools installed"

################################################################################
# Final Steps
################################################################################

print_info ""
print_info "=================================="
print_success "Server Setup Complete!"
print_info "=================================="
print_info ""
print_info "Next Steps:"
print_info "1. Edit /opt/gearpulse/.env with your API keys"
print_info "2. Upload your code to /opt/gearpulse/"
print_info "3. Initialize database: python orchestrator.py --mode init"
print_info "4. Start WordPress: cd /opt/gearpulse && docker-compose up -d"
print_info "5. Configure domain DNS to point to this server"
print_info "6. Setup SSL: certbot --nginx"
print_info "7. Complete WordPress setup at http://yourdomain.com"
print_info ""
print_info "Useful Commands:"
print_info "- View logs: tail -f /var/log/gearpulse/*.log"
print_info "- Check cron jobs: sudo -u gearpulse crontab -l"
print_info "- WordPress: docker-compose -f /opt/gearpulse/docker-compose.yml up -d"
print_info "- Database: sudo -u postgres psql gearpulse"
print_info ""
print_info "Security Reminders:"
print_info "- Change all passwords in .env and docker-compose.yml"
print_info "- Setup SSH key authentication and disable password login"
print_info "- Configure fail2ban for brute force protection"
print_info "- Setup automated backups to external storage"
print_info ""
print_success "Happy automating!"
