# Deployment

## Streamlit Community Cloud (simplest)
1. Push the repo to GitHub.
2. Create the app with main file `app.py`.
3. In **App settings > Secrets**, paste the contents of `.streamlit/secrets.toml.example` with real values.
4. Deploy. The app works without any secret; each secret only enables a feature.

## Gmail contact form
1. Turn on 2-Step Verification for the Gmail account.
2. Create an **app password** (Google Account > Security > App passwords).
3. Set `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` (spaces are ignored) and `CONTACT_TO_EMAIL` (where messages should arrive; defaults to the Gmail address).
4. Send a test message from the About page. Visitors' addresses are used as `Reply-To`, so replying goes to them.

## Docker / any VM
```bash
docker build -t volatilitylab .
docker run -d -p 8501:8501 --env-file .env --restart unless-stopped volatilitylab
```
Put it behind a reverse proxy that terminates TLS (Caddy, Nginx, a cloud load balancer). Streamlit needs WebSocket support on `/_stcore/stream`.

## Production checklist
- [ ] Secrets set via environment or secrets manager, not committed
- [ ] `make lock` and deploy from `requirements.lock`
- [ ] HTTPS enabled; WebSockets allowed
- [ ] `make audit` clean
- [ ] Optional `COINGECKO_API_KEY` if traffic is high
