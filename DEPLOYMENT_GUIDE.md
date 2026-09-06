# Deployment Guide for Interior Design Agent

## Quick Deploy Options

### Option 1: Render (Recommended - Free Tier)

#### Step 1: Push to GitHub
1. Create a new repository on GitHub named `interior-design-agent`
2. Run these commands:
```bash
git remote add origin https://github.com/YOUR_USERNAME/interior-design-agent.git
git branch -M main
git push -u origin main
```

#### Step 2: Deploy on Render
1. Go to [render.com](https://render.com) and sign up (free)
2. Click "New +" → "Web Service"
3. Connect your GitHub repository
4. Configure:
   - **Name**: `interior-design-agent`
   - **Environment**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn wsgi:app`
   - **Instance Type**: Free

5. Add Environment Variables:
   - `MISTRAL_API_KEY`: `dX2EwoY3FoHWagPgFJOqdn1D8P8wCRym`
   - `AGENT_MODEL`: `ministral-8b-latest`
   - `JUDGE_MODEL`: `ministral-8b-latest`
   - `USE_MOCK`: `false`
   - `MIN_API_INTERVAL_S`: `1.5`

6. Click "Create Web Service"
7. Wait 3-5 minutes for deployment
8. Your app will be live at: `https://interior-design-agent.onrender.com`

### Option 2: Railway (Alternative)

1. Go to [railway.app](https://railway.app)
2. Click "Deploy from GitHub repo"
3. Select your repository
4. Add the same environment variables
5. Deploy!

### Option 3: PythonAnywhere (Free)

1. Go to [pythonanywhere.com](https://www.pythonanywhere.com)
2. Create a free account
3. Upload your code or clone from GitHub
4. Create a web app with manual configuration
5. Set virtualenv and point to `wsgi.py`

## Post-Deployment Checklist

- [ ] App loads at the deployed URL
- [ ] Can select a brief and get results
- [ ] AI mode works (test with a brief)
- [ ] Mock mode works (toggle in UI)
- [ ] No errors in logs

## Sharing with HR

Once deployed, share:
1. **Live URL**: `https://your-app-name.onrender.com`
2. **GitHub Repo**: Your repository URL
3. **README.md**: Updated with live demo link

## Troubleshooting

### Common Issues:
- **Build fails**: Check Python version in requirements.txt
- **App crashes**: Check environment variables are set correctly
- **API errors**: Verify MISTRAL_API_KEY is valid
- **Timeout**: Increase gunicorn timeout in Procfile

### Support:
- Render docs: https://render.com/docs
- Check logs in Render dashboard
- Test locally first with `python webapp.py`
