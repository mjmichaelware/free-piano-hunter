from free_piano_hunter.errors import Unavailable
from free_piano_hunter.sources.facebook import check_facebook
from free_piano_hunter.sources.ksl import check_ksl


class LoginHTTP:
    def get(self, source, url, **kwargs):
        return {"status": 200, "url": "https://www.facebook.com/login.php", "body": "<html>login</html>"}


class ForbiddenHTTP:
    def get(self, source, url, **kwargs):
        from free_piano_hunter.errors import Blocked

        raise Blocked("HTTP 403")


def test_facebook_login_is_unavailable(cfg):
    try:
        check_facebook(LoginHTTP(), cfg)
        assert False, "expected Unavailable"
    except Unavailable as exc:
        assert "login" in str(exc).lower()


def test_ksl_403_is_unavailable():
    try:
        check_ksl(ForbiddenHTTP())
        assert False, "expected Unavailable"
    except Unavailable as exc:
        assert "blocked" in str(exc).lower() or "403" in str(exc)
