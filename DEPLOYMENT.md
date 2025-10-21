# DUT Res League - Deployment Guide

## Deployment Options

### Option 1: Railway (Recommended - Always Online)

1. **Create Railway Account**
   - Go to https://railway.app
   - Sign up with GitHub account

2. **Deploy Steps**
   - Click "New Project"
   - Select "Deploy from GitHub repo"
   - Choose your repository
   - Railway will automatically detect Flask app

3. **Environment Variables** (Set in Railway dashboard)
   ```
   FLASK_ENV=production
   PORT=5000
   ```

4. **Domain Setup**
   - Railway provides free subdomain: yourapp.railway.app
   - Custom domain available in settings

### Option 2: Render

1. **Create Render Account**
   - Go to https://render.com
   - Sign up with GitHub

2. **Deploy Steps**
   - Click "New Web Service"
   - Connect GitHub repository
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python app.py`

3. **Environment Variables**
   ```
   FLASK_ENV=production
   ```

### Option 3: DigitalOcean App Platform

1. **Create DigitalOcean Account**
   - Go to https://digitalocean.com
   - Create account

2. **Deploy Steps**
   - Go to App Platform
   - Create app from GitHub
   - Select repository
   - Choose Python buildpack

## Pre-Deployment Checklist

✅ **Files Created:**
- `Procfile` - Tells server how to run app
- `runtime.txt` - Specifies Python version
- `requirements.txt` - Updated with all dependencies

✅ **Code Updates:**
- App configured for production
- Database initialization included
- Port configuration for hosting

## Post-Deployment

1. **Test the application**
   - Visit your deployed URL
   - Create admin account
   - Test all features

2. **Database Management**
   - Database is automatically created on first run
   - SQLite file persists on most platforms

3. **Custom Domain** (Optional)
   - Most platforms support custom domains
   - Configure DNS to point to your app

## Recommended: Railway Deployment

**Why Railway:**
- ✅ Free tier with no sleeping
- ✅ Automatic HTTPS
- ✅ Easy GitHub integration
- ✅ Built-in monitoring
- ✅ One-click deployments

**Cost:** Free tier includes:
- 512MB RAM
- $5 monthly credit
- Always online (no sleeping)

## Support

- Railway: Check their documentation at docs.railway.app
- Render: Support at render.com/docs
- DigitalOcean: docs.digitalocean.com

## Important Notes

1. **Database Persistence**
   - SQLite database persists across deployments
   - For high traffic, consider PostgreSQL upgrade

2. **File Uploads**
   - Uploaded player images work on all platforms
   - Files persist on most hosting services

3. **Timezone**
   - App configured for South African Standard Time (SAST)
   - Works correctly on all hosting platforms

Your DUT Res League application is now ready for deployment! 🚀