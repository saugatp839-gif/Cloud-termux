# REX Cloud Termux

A chat-style web interface for a private Debian Linux shell hosted on Railway.

## Flat project layout
All project files are in the root. The only folder is `template/`, containing the complete
`index.html` website template.

## Firebase setup
1. Open Firebase Console for project `tempmail-57378`.
2. Authentication -> Sign-in method: enable **Email/Password** and **Google**.
3. Authentication -> Settings -> Authorized domains: add your Railway domain.
4. Realtime Database: create/enable the database.
5. Realtime Database -> Rules: paste the contents of `database.rules.json`.
6. Create your first user through the website. For Google sign-in, select Google.
7. For Railway, create a Firebase service account key in Project settings -> Service accounts.
   Add its entire JSON as `FIREBASE_SERVICE_ACCOUNT_JSON`.
8. Add `FIREBASE_DATABASE_URL` and optionally `ALLOWED_UIDS` to Railway variables.
   `ALLOWED_UIDS` should be your Firebase Authentication UID if you want to restrict access.

The Firebase web config is already included in `template/index.html`. It is a public client
configuration, not an admin credential. Never put the service-account private key in HTML.

## Railway deployment
1. Upload these files to a GitHub repository.
2. Create a Railway service from that repository. Railway uses the included Dockerfile.
3. Add a Railway Volume mounted at `/workspace`.
4. Set environment variables:
   - `FIREBASE_DATABASE_URL=https://tempmail-57378-default-rtdb.firebaseio.com`
   - `FIREBASE_SERVICE_ACCOUNT_JSON` = full service-account JSON (one-line JSON is easiest)
   - `ALLOWED_UIDS` = your Firebase UID (recommended; leave empty only if you want all signed-in accounts)
5. Deploy and open the Railway domain.
6. Firebase Authentication -> Settings -> Authorized domains: add that exact Railway domain.

## Features
- Email/password account creation with username, sign-in, Google sign-in, and password reset email.
- Each session has its own saved chat history in Firebase.
- Chat/command text is saved; live shell output is streamed to the browser and is not persisted as logs.
- Real interactive bash shell in a Debian container; `pkg` is a Termux-style alias for apt.
- Session working files are stored under `/workspace/sessions/<uid>/<session-id>` on the Railway Volume.

## Important limitations
This runs Debian Linux, not Android Termux. Some Termux/Android-only packages are unavailable.
The browser can reconnect to a running process while the same Railway container remains alive.
Processes are interrupted by container restarts, redeployments, or crashes; workspace files persist
on the Railway Volume. Railway plan/resource limits apply. This is a powerful remote shell:
keep access private, use a strong password, and set ALLOWED_UIDS.
