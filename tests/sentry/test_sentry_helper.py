from django.test import TestCase

from ambient_toolbox.sentry.helpers import SentryEventScrubber, strip_sensitive_data_from_sentry_event


class SentryEventScrubberTest(TestCase):
    """Test suite for SentryEventScrubber."""

    def test_init_with_defaults(self):
        """Test initialization with default parameters."""
        scrubber = SentryEventScrubber()
        self.assertEqual(scrubber.denylist, [])
        self.assertEqual(
            scrubber.standard_denylist,
            ["username", "email", "ip_address", "serializer", "admin"],
        )

    def test_init_with_custom_denylist(self):
        """Test initialization with custom denylist."""
        custom_denylist = ["password", "token"]
        scrubber = SentryEventScrubber(denylist=custom_denylist)
        self.assertEqual(scrubber.denylist, custom_denylist)
        self.assertEqual(
            scrubber.standard_denylist,
            ["username", "email", "ip_address", "serializer", "admin"],
        )

    def test_init_with_standard_denylist_disabled(self):
        """Test initialization with standard_denylist disabled."""
        scrubber = SentryEventScrubber(standard_denylist=False)
        self.assertEqual(scrubber.denylist, [])
        self.assertEqual(scrubber.standard_denylist, [])

    def test_init_with_none_denylist(self):
        """Test initialization with None denylist."""
        scrubber = SentryEventScrubber(denylist=None)
        self.assertEqual(scrubber.denylist, [])

    def test_init_with_both_denylists(self):
        """Test initialization with both custom and standard denylist."""
        custom_denylist = ["password", "token"]
        scrubber = SentryEventScrubber(denylist=custom_denylist, standard_denylist=True)
        self.assertEqual(scrubber.denylist, custom_denylist)
        self.assertEqual(
            scrubber.standard_denylist,
            ["username", "email", "ip_address", "serializer", "admin"],
        )

    def test_scrub_sensitive_data_from_sentry_event_default(self):
        """Test that the standard denylist and the SDK default denylist are scrubbed from all event sections."""
        event = {
            "request": {
                "headers": {"Authorization": "Bearer abc", "Accept": "text/html"},
                "cookies": {"sessionid": "abc", "theme": "dark"},
                "data": {"password": "secret123", "title": "Hello"},
            },
            "extra": {"admin": True, "task": "export"},
            "user": {"id": "1", "email": "test@example.com", "username": "me", "ip_address": "127.0.0.1"},
            "breadcrumbs": {"values": [{"data": {"token": "abc", "url": "/"}}]},
            "exception": {
                "values": [
                    {"stacktrace": {"frames": [{"vars": {"serializer": "<Serializer>", "count": 3}}]}},
                ]
            },
            "threads": {"values": [{"stacktrace": {"frames": [{"vars": {"api_key": "abc"}}]}}]},
            "stacktrace": {"frames": [{"vars": {"X-CSRFToken": "abc"}}]},
            "spans": [{"data": {"credentials": "abc", "db.system": "postgresql"}}],
        }

        result = SentryEventScrubber().scrub_sensitive_data_from_sentry_event(event, None)

        self.assertIs(result, event)
        self.assertEqual(result["request"]["headers"], {"Authorization": "[Filtered]", "Accept": "text/html"})
        self.assertEqual(result["request"]["cookies"], {"sessionid": "[Filtered]", "theme": "dark"})
        self.assertEqual(result["request"]["data"], {"password": "[Filtered]", "title": "Hello"})
        self.assertEqual(result["extra"], {"admin": "[Filtered]", "task": "export"})
        self.assertEqual(result["user"], {"id": "1", "email": "[Filtered]", "username": "[Filtered]"})
        self.assertEqual(result["breadcrumbs"]["values"][0]["data"], {"token": "[Filtered]", "url": "/"})
        self.assertEqual(
            result["exception"]["values"][0]["stacktrace"]["frames"][0]["vars"],
            {"serializer": "[Filtered]", "count": 3},
        )
        self.assertEqual(result["threads"]["values"][0]["stacktrace"]["frames"][0]["vars"], {"api_key": "[Filtered]"})
        self.assertEqual(result["stacktrace"]["frames"][0]["vars"], {"X-CSRFToken": "[Filtered]"})
        self.assertEqual(result["spans"][0]["data"], {"credentials": "[Filtered]", "db.system": "postgresql"})

    def test_scrub_sensitive_data_from_sentry_event_custom_denylist(self):
        """Test that keys of a custom denylist are scrubbed on top of the standard ones."""
        event = {"extra": {"iban": "DE00", "Email": "test@example.com", "task": "export"}}

        result = SentryEventScrubber(denylist=["IBAN"]).scrub_sensitive_data_from_sentry_event(event, None)

        self.assertEqual(result["extra"], {"iban": "[Filtered]", "Email": "[Filtered]", "task": "export"})

    def test_scrub_sensitive_data_from_sentry_event_no_standard_denylist(self):
        """Test that only the SDK default denylist applies when the standard denylist is disabled."""
        event = {"user": {"email": "test@example.com", "ip_address": "127.0.0.1"}, "extra": {"secret": "abc"}}

        result = SentryEventScrubber(standard_denylist=False).scrub_sensitive_data_from_sentry_event(event, None)

        self.assertEqual(result["user"], {"email": "test@example.com"})
        self.assertEqual(result["extra"], {"secret": "[Filtered]"})

    def test_scrub_sensitive_data_from_sentry_event_request_data_as_list(self):
        """Test that dictionaries nested in list-shaped request data are scrubbed."""
        event = {"request": {"data": [{"password": "abc"}, [{"token": "abc", "name": "x"}], "plain"]}}

        result = SentryEventScrubber().scrub_sensitive_data_from_sentry_event(event, None)

        self.assertEqual(
            result["request"]["data"], [{"password": "[Filtered]"}, [{"token": "[Filtered]", "name": "x"}], "plain"]
        )

    def test_scrub_sensitive_data_from_sentry_event_is_not_recursive_in_dicts(self):
        """Test that nested dictionaries are left untouched, like the sentry-sdk default scrubber does."""
        event = {"extra": {"payload": {"password": "abc"}}}

        result = SentryEventScrubber().scrub_sensitive_data_from_sentry_event(event, None)

        self.assertEqual(result["extra"], {"payload": {"password": "abc"}})

    def test_scrub_sensitive_data_from_sentry_event_tolerates_unexpected_shapes(self):
        """Test that sections with unexpected types are skipped instead of raising."""
        event = {
            "request": "not-a-dict",
            "extra": None,
            "user": ["not", "a", "dict"],
            "breadcrumbs": {"values": "not-a-list"},
            "exception": {"values": [None, {"stacktrace": {"frames": [None, {"vars": "x"}]}}]},
            "threads": "not-a-dict",
            "stacktrace": {"frames": None},
            "spans": [None, {"data": None}],
        }

        result = SentryEventScrubber().scrub_sensitive_data_from_sentry_event(event, None)

        self.assertIs(result, event)

    def test_scrub_sensitive_data_from_sentry_event_empty_event(self):
        """Test that an empty event is returned unchanged."""
        self.assertEqual(SentryEventScrubber().scrub_sensitive_data_from_sentry_event({}, None), {})


class StripSensitiveDataTest(TestCase):
    """Test suite for strip_sensitive_data_from_sentry_event function."""

    def test_strip_sensitive_data_from_sentry_event_regular(self):
        """Test stripping all sensitive fields from a complete event."""
        event = {"user": {"email": "mymail@example.com", "ip_address": "127.0.0.1", "username": "my-user"}}

        self.assertIsInstance(strip_sensitive_data_from_sentry_event(event, None), dict)

    def test_strip_sensitive_data_from_sentry_event_missing_key_email(self):
        """Test stripping when email field is missing."""
        event = {"user": {"ip_address": "127.0.0.1", "username": "my-user"}}

        self.assertIsInstance(strip_sensitive_data_from_sentry_event(event, None), dict)

    def test_strip_sensitive_data_from_sentry_event_missing_key_ip_address(self):
        """Test stripping when ip_address field is missing."""
        event = {"user": {"email": "mymail@example.com", "username": "my-user"}}

        stripped_event = strip_sensitive_data_from_sentry_event(event, None)

        self.assertIsInstance(stripped_event, dict)
        self.assertNotIn("email", stripped_event["user"].keys())
        self.assertNotIn("username", stripped_event["user"].keys())

    def test_strip_sensitive_data_from_sentry_event_missing_key_username(self):
        """Test stripping when username field is missing."""
        event = {"user": {"email": "mymail@example.com", "ip_address": "127.0.0.1"}}

        stripped_event = strip_sensitive_data_from_sentry_event(event, None)

        self.assertIsInstance(stripped_event, dict)
        self.assertNotIn("email", stripped_event["user"].keys())
        self.assertNotIn("ip_address", stripped_event["user"].keys())

    def test_strip_sensitive_data_removes_all_fields(self):
        """Test that all sensitive fields are actually removed."""
        event = {
            "user": {
                "id": "123",
                "email": "mymail@example.com",
                "ip_address": "127.0.0.1",
                "username": "my-user",
            }
        }

        stripped_event = strip_sensitive_data_from_sentry_event(event, None)

        # Check that sensitive fields are removed
        self.assertNotIn("email", stripped_event["user"])
        self.assertNotIn("username", stripped_event["user"])
        self.assertNotIn("ip_address", stripped_event["user"])
        # Check that non-sensitive field remains
        self.assertIn("id", stripped_event["user"])
        self.assertEqual(stripped_event["user"]["id"], "123")

    def test_strip_sensitive_data_missing_user_key(self):
        """Test behavior when 'user' key is missing entirely."""
        event = {"other": "data"}

        # Should not raise an error
        stripped_event = strip_sensitive_data_from_sentry_event(event, None)

        self.assertIsInstance(stripped_event, dict)
        self.assertEqual(stripped_event, {"other": "data"})

    def test_strip_sensitive_data_empty_user_dict(self):
        """Test behavior with empty user dict."""
        event = {"user": {}}

        stripped_event = strip_sensitive_data_from_sentry_event(event, None)

        self.assertIsInstance(stripped_event, dict)
        self.assertEqual(stripped_event["user"], {})
