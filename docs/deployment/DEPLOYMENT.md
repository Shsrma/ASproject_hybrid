# 🚀 Vercel Deployment Guide

This guide walks you through deploying BlockShareCloud to Vercel, a serverless platform optimized for modern web applications.

## Prerequisites

- [Vercel CLI](https://vercel.com/docs/cli) installed
- Vercel account (free tier available)
- IPFS node running (local or Pinata/Infura)
- Java 25+ for microservice (optional for Vercel)

## Quick Start

### 1. Install Vercel CLI

```bash
npm install -g vercel
```

### 2. Login to Vercel

```bash
vercel login
```

### 3. Configure Environment Variables

Create a `.env.production.local` file with production values:

```env
FLASK_ENV=production
IPFS_HOST=https://your-ipfs-provider.com
IPFS_PORT=443
JAVA_API_URL=https://your-java-service.example.com
SECRET_KEY=<generate-with: python -c "import secrets; print(secrets.token_hex(32))">
MAX_FILE_SIZE=104857600
LOG_LEVEL=INFO
```

### 4. Deploy to Vercel

```bash
vercel deploy
```

Or for automatic deployments from GitHub:

```bash
vercel --prod
```

## Configuration Details

### vercel.json Structure

The `vercel.json` file contains:

```json
{
  "version": 2,
  "name": "blocksharecloud",
  "env": { /* environment variables */ },
  "buildCommand": "pip install requirements.txt && mvn clean package",
  "startCommand": "gunicorn -w 4 -b 0.0.0.0:${PORT} app:app"
}
```

### Build Process

1. Install Python dependencies: `pip install -r requirements.txt`
2. Build Java microservice: `mvn clean package -DskipTests`
3. Pack Flask app for deployment

### Runtime Configuration

- **Python Version**: 3.11 (configurable in vercel.json)
- **Memory**: 512MB (default)
- **Timeout**: 60 seconds (max for free tier)
- **Concurrency**: Handled by Vercel

## Environment Variables

Set these in Vercel Dashboard → Settings → Environment Variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `FLASK_ENV` | Flask environment | `production` |
| `IPFS_HOST` | IPFS API URL | `https://ipfs.infura.io` |
| `IPFS_PORT` | IPFS port | `443` |
| `SECRET_KEY` | Flask secret | `<32-char-random-hex>` |
| `JAVA_API_URL` | Java service URL | `https://java-service.example.com` |
| `MAX_FILE_SIZE` | Max upload size | `104857600` |
| `LOG_LEVEL` | Log level | `INFO` |

## Handling Large Files

⚠️ **Vercel Limitation**: Free tier has 10MB request/response limit

**Solutions:**
1. Use Cloud Storage (AWS S3, Google Cloud Storage)
2. Direct IPFS upload from frontend
3. Upgrade to Pro tier ($20/month, 50MB limit)

## Java Microservice Deployment

### Option 1: Deploy Separately to Heroku

```bash
cd java
heroku create blocksharecloud-java
git push heroku main
```

### Option 2: Deploy to Railway

```bash
railway link
railway up
```

Then set `JAVA_API_URL` to your Railway domain.

## Database (Optional)

For persistent blockchain storage:

### PostgreSQL on Vercel KV

```env
DATABASE_URL=postgresql://user:pass@host/db
```

### Using Supabase

1. Create project: https://supabase.com
2. Get connection string
3. Set `DATABASE_URL` env var

## Monitoring

### Vercel Analytics

- Dashboard: https://vercel.com/dashboard
- Real-time logs: `vercel logs`
- View function execution: `vercel logs --follow`

### Enable Debug Logging

```bash
vercel env add LOG_LEVEL DEBUG
vercel deploy --prod
```

## Health Check

Verify deployment:

```bash
# Get your Vercel domain
DOMAIN=$(vercel domains list | grep blocksharecloud)

# Test health endpoint
curl https://${DOMAIN}/health
```

Expected response:
```json
{"status": "ok"}
```

## Common Issues

### Issue: `Module not found: python`

**Solution**: Ensure `PYTHONPATH` includes project root:

```bash
vercel env add PYTHONPATH /var/task
```

### Issue: Timeout on file upload

**Reason**: Vercel free tier max 10MB, timeout 60s

**Solution**: 
- Use chunked uploads
- Store to S3, then process
- Upgrade to Pro tier

### Issue: CORS errors

**Solution**: Already handled in Flask config, but verify:

```python
CORS_ORIGINS = ["https://your-domain.vercel.app"]
```

### Issue: Java service not reachable

**Solution**: Ensure Java service is deployed and `JAVA_API_URL` is correct:

```bash
curl https://your-java-service.example.com/health
```

## Scaling Considerations

### Free Tier (No Cost)
- 100GB bandwidth/month
- Unlimited deployments
- Shared functions (cold starts ~2-3s)
- Max 10MB request body

### Pro Tier ($20/month)
- 1TB bandwidth/month
- Priority support
- 50MB request body
- 1% cold starts

### Enterprise
- Custom limits
- Dedicated support
- SLA guarantee

## GitHub Integration

### Automatic Deployments

1. Push to `main` branch
2. Vercel auto-deploys
3. Get automatic preview links for PRs

### Preview Deployments

```bash
# Create preview for PR
vercel deploy --confirm
```

## Rollback

```bash
# List deployments
vercel list

# Rollback to specific deployment
vercel promote <deployment-id>
```

## Performance Optimization

### Reduce Cold Starts

1. Keep dependencies minimal
2. Use serverless functions strategically
3. Cache frequently used data

### Optimize Build Time

```bash
# Current: ~45 seconds
# Goal: < 30 seconds

# Use Docker caching
vercel build --local
```

## Security

### Secrets Management

1. Use Vercel KV for secrets
2. Never commit `.env` files
3. Rotate `SECRET_KEY` monthly

### SSL/TLS

- Automatic HTTPS for all deployments
- Free Let's Encrypt certificates
- Auto-renewal enabled

## Troubleshooting

### View logs

```bash
vercel logs --limit 50
```

### Check function execution

```bash
vercel functions list
```

### Debug locally

```bash
vercel dev
```

## Success Checklist

- [ ] Environment variables configured
- [ ] Python dependencies install cleanly
- [ ] Java build completes successfully
- [ ] Health endpoint responds (`/health`)
- [ ] Upload endpoint works (`/upload`)
- [ ] Download endpoint works (`/download`)
- [ ] CORS headers present
- [ ] Logs viewable in dashboard

## Next Steps

1. Set up custom domain: `vercel domains add blocksharecloud.com`
2. Enable analytics: Dashboard → Analytics
3. Set up error tracking (Sentry, Rollbar)
4. Configure CD/CI for auto-deployments
5. Monitor performance metrics

## Support

- **Vercel Docs**: https://vercel.com/docs
- **Status Page**: https://www.vercel-status.com
- **Community**: https://vercel.com/support

---

**Deployed?** 🎉 Share your live URL!

**Issues?** Check logs: `vercel logs --follow`
