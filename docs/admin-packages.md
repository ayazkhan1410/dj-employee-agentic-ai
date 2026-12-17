# Verifying the four Brightcart integrations

The packages are pinned in [requirements.txt](../requirements.txt). This walkthrough assumes a development database with disposable accounts. See the [README](../README.md#monitoring-login-protection-and-history) for installation.

## 1. Test login protection

1. Use a test staff account for [admin login](http://localhost:9000/admin/login/). Keep your main administrator account separate.
2. Enter an incorrect password five times from the same client. The fifth failure should return HTTP 429. Even a correct password should now be blocked for that login identifier and IP.
3. Review **Login security → Access attempts** from another administrator account. Wait 15 minutes without another attempt, or reset just the test username with `python manage.py axes_reset_username teststaff`. Verify that valid credentials work again.
4. Repeat with a disposable customer in the [Swagger login operation](http://localhost:9000/api/docs/). Use the lowercased email for the reset, e.g. `python manage.py axes_reset_username test@example.com`. The API returns a JSON detail message on lockout and issues no tokens.

The [JWT serializer](../accounts/serializers.py) passes the underlying Django request to authentication. Axes runs first, then the [Brightcart backend](../accounts/backends.py) checks the email for JWT login or the username for admin login. A successful JWT login sends the Django login signal without creating a session. It also updates the last-login timestamp.

A username and an email can be distinct identifiers for the same account. This policy counts failures separately for each identifier and client IP. Behind a reverse proxy, verify what Django receives as the client IP before deploying. Only trust forwarding headers from a trusted proxy. See [Axes configuration](https://django-axes.readthedocs.io/en/stable/2_installation.html) and [reset commands](https://django-axes.readthedocs.io/en/latest/3_usage.html).

## 2. Check database health

1. Open [the health dashboard](http://localhost:9000/health/) or request JSON with `curl -i -H 'Accept: application/json' http://localhost:9000/health/`.
2. Look for HTTP 200 and the database result `OK`. A failed database check returns HTTP 500 in JSON. The probe runs a simple database query and makes no AI requests.
3. Set `HEALTH_CHECK_AUTH_TOKEN` to a private value in your server environment to require a bearer token. Restart your development server to reload settings. Requests without the correct token should now receive HTTP 403.
4. With the same token exported in your shell, test the protected endpoint.

```bash
curl -i -H "Authorization: Bearer $HEALTH_CHECK_AUTH_TOKEN" \
  -H 'Accept: application/json' http://localhost:9000/health/
```

The [health view](../ai_employee/health.py) implements token enforcement for version 4.8.0. Keep the endpoint internal or set a token before exposing it. For a direct local database check without a web server, run `python manage.py health_check health_check --no-http`. This bypasses HTTP authentication and tests database connectivity only. See [HealthCheck setup](https://codingjoe.dev/django-health-check/install/).

## 3. Review an order revision

1. Open a disposable order and choose **History**. Follow a revision link to see its saved fields.
2. Change its status, save, then open **History** again. Compare the editor, time and status. A new revision should appear.
3. Apply **Update order status** to test orders from the list. Only orders that actually changed get a new revision.
4. Move a test order to the recycle bin and restore it. Both operations create revisions. History is read-only. Restore orders through **Recycle bin** to keep their related records together.

[Order](../orders/models.py) is the tracked model. Existing orders receive an initial snapshot during migration. Earlier edits cannot be reconstructed. The [bulk status action](../super_admin/status.py) uses the history-aware bulk helper and [recycling](../super_admin/recycle.py) saves the tracked order explicitly. Plain queryset updates bypass history signals. Historical rows can retain customer contact information after an order is deleted. Plan access and retention accordingly. See [admin integration](https://django-simple-history.readthedocs.io/en/latest/admin.html) and [bulk update limitations](https://django-simple-history.readthedocs.io/en/latest/common_issues.html).

## 4. Profile the order list locally

1. Use disposable local data. Run the following from the project root with the virtual environment active. These flags apply only to the commands shown.

```bash
DEBUG=True ENABLE_SILK=True python manage.py migrate --noinput
DEBUG=True ENABLE_SILK=True python manage.py runserver 127.0.0.1:8000
```

2. Sign in as a superuser at [local admin](http://127.0.0.1:8000/admin/). Load **Orders** once. Visit **SQL profiler** in the sidebar or [open Silk](http://127.0.0.1:8000/silk/).
3. Inspect the GET request, time spent in SQL and repeated queries. Requests to login, chat, exports and the rest of the API are outside the capture rule.
4. Stop the temporary server with Ctrl+C. On a normal start with `ENABLE_SILK=False`, the profiler route is absent. Turning off Silk leaves previously captured rows in the database.

The [settings](../ai_employee/settings.py) require both flags, restrict access to superusers and set a target of 100 recorded requests. SQL and query strings can contain customer details even with request and response body capture disabled. Keep profiling off in production. See [Silk configuration](https://pypi.org/project/django-silk/).
