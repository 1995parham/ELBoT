# Security

ELBoT holds the login of a whole Telegram account, so a fault in it can be serious. Report one privately through [Report a vulnerability](https://github.com/1995parham/ELBoT/security/advisories/new), not in a public issue. Only the latest release gets fixes.

If a login key leaks, end that session first: Telegram → Settings → Devices, or `sessions --terminate`. A new password does not end it.

Not a vulnerability: the `api_id` and `api_hash` in a released file can be read by anyone. They identify the application and log nobody in.
