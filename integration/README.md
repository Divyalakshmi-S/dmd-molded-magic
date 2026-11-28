# Persistent backend integration staging

This branch contains the database migration and PostgreSQL adapter prepared for the existing V4 full backend. It is intentionally not deployed on the customer website. The complete adapted V4 application and its 12 passing local tests were packaged separately; its full source has not yet been transferred to this branch.

## Required before deployment

- Authorize a Supabase project and securely configure a persistent DATABASE_URL. No SQLite fallback is permitted on Render.
- Apply and verify the private, empty schema with a restricted server-side connection. No mock products, users, orders or financial data are seeded. No public client has database credentials.
- Deploy the full server-backed application, verify PostgreSQL transactions and real Admin account provisioning, preserve the current brand assets, and remove shared review credentials.
- Use Razorpay test keys and webhook secret only in a separate test environment/database. Verify gateway order creation, HMAC signatures, captured-payment amount/currency, duplicate events, stock and refunds. No live payments or customer checkout until integration verification and explicit launch approval.

Local regression tests used SQLite and mocked gateway responses; no Supabase connection or actual Razorpay transaction has been verified. No secret values are stored here. The current public preview remains untouched.
