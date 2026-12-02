from collections.abc import Iterator

# Mirrors the denylists sentry-sdk 2.x applies by default, so the scrubber protects the same keys independently of
# the installed sentry-sdk version.
DEFAULT_DENYLIST = [
    "password",
    "passwd",
    "secret",
    "api_key",
    "apikey",
    "auth",
    "credentials",
    "mysql_pwd",
    "privatekey",
    "private_key",
    "token",
    "session",
    "csrftoken",
    "sessionid",
    "x_csrftoken",
    "set_cookie",
    "cookie",
    "authorization",
    "proxy-authorization",
    "x_api_key",
    "aiohttp_session",
    "connect.sid",
    "csrf_token",
    "csrf",
    "_csrf",
    "_csrf_token",
    "PHPSESSID",
    "_session",
    "symfony",
    "user_session",
    "_xsrf",
    "XSRF-TOKEN",
]

DEFAULT_PII_DENYLIST = [
    "x_forwarded_for",
    "x_real_ip",
    "ip_address",
    "remote_addr",
]

SENSITIVE_DATA_SUBSTITUTE = "[Filtered]"


class SentryEventScrubber:
    """
    Add this to the before_send and the before_send_transaction hook in order to remove all sensitive data from
    a Sentry event. It will also remove sensitive data in stacktraces.

    Works with sentry-sdk 1.x, 2.x and 3.x, since it does not depend on the SDK's internal scrubbing code.

    Usage:
    before_send = SentryEventScrubber().scrub_sensitive_data_from_sentry_event
    before_send_transaction = SentryEventScrubber().scrub_sensitive_data_from_sentry_event
    """

    def __init__(self, denylist: list[str] | None = None, standard_denylist: bool | None = True) -> None:
        """
        Arguments:
        ---------
        denylist: A list of keys that should be scrubbed from the Sentry event.
        standard_denylist: By default, certain keys are already scrubbed from the event.

        """
        self.denylist = [] if denylist is None else denylist
        self.standard_denylist = (
            [
                "username",
                "email",
                "ip_address",
                "serializer",
                "admin",
            ]
            if standard_denylist
            else []
        )

    @staticmethod
    def _normalize_key(key: str) -> str:
        return key.lower().replace("-", "_")

    def _get_normalized_denylist(self) -> set[str]:
        return {
            self._normalize_key(key)
            for key in DEFAULT_DENYLIST + DEFAULT_PII_DENYLIST + self.standard_denylist + self.denylist
        }

    def _scrub_dict(self, data: object, denylist: set[str]) -> None:
        if not isinstance(data, dict):
            return
        for key in data:
            if isinstance(key, str) and self._normalize_key(key) in denylist:
                data[key] = SENSITIVE_DATA_SUBSTITUTE

    def _scrub_dicts_in_list(self, data: object, denylist: set[str]) -> None:
        if not isinstance(data, list):
            return
        for item in data:
            self._scrub_dict(item, denylist)
            self._scrub_dicts_in_list(item, denylist)

    @staticmethod
    def _iter_values(container: object) -> Iterator[dict]:
        if not isinstance(container, dict):
            return
        values = container.get("values")
        if not isinstance(values, list):
            return
        yield from (value for value in values if isinstance(value, dict))

    def _iter_frames(self, event: dict) -> Iterator[dict]:
        stacktraces = [event.get("stacktrace")]
        stacktraces += [thread.get("stacktrace") for thread in self._iter_values(event.get("threads"))]
        stacktraces += [exception.get("stacktrace") for exception in self._iter_values(event.get("exception"))]
        for stacktrace in stacktraces:
            if not isinstance(stacktrace, dict):
                continue
            frames = stacktrace.get("frames")
            if isinstance(frames, list):
                yield from (frame for frame in frames if isinstance(frame, dict))

    def scrub_sensitive_data_from_sentry_event(self, event, _hint):
        denylist = self._get_normalized_denylist()

        request = event.get("request")
        if isinstance(request, dict):
            self._scrub_dict(request.get("headers"), denylist)
            self._scrub_dict(request.get("cookies"), denylist)
            self._scrub_dict(request.get("data"), denylist)
            self._scrub_dicts_in_list(request.get("data"), denylist)

        self._scrub_dict(event.get("extra"), denylist)

        user = event.get("user")
        if isinstance(user, dict):
            user.pop("ip_address", None)
            self._scrub_dict(user, denylist)

        for breadcrumb in self._iter_values(event.get("breadcrumbs")):
            self._scrub_dict(breadcrumb.get("data"), denylist)

        for frame in self._iter_frames(event):
            self._scrub_dict(frame.get("vars"), denylist)

        spans = event.get("spans")
        if isinstance(spans, list):
            for span in spans:
                if isinstance(span, dict):
                    self._scrub_dict(span.get("data"), denylist)

        return event


def strip_sensitive_data_from_sentry_event(event, hint):
    """
    A more lightweight way of cleaning sensitive data from the sentry event.

    Helper method to strip sensitive user data from the sentry event, e.g. when the SDK is configured to send user data.
    All user-related data except the internal user id will be removed.
    Variable "hint" contains information about the error itself which we don't need here.
    Requires "sentry-sdk>=1.5.0" to work.
    """
    try:
        del event["user"]["username"]
    except KeyError:
        pass
    try:
        del event["user"]["email"]
    except KeyError:
        pass
    try:
        del event["user"]["ip_address"]
    except KeyError:
        pass
    return event
