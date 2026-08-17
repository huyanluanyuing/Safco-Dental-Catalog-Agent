from safco_agent.gemini import GeminiFallback


def test_gemini_fallback_is_disabled_without_api_key():
    fallback = GeminiFallback(api_key=None, model="gemini-2.0-flash")

    assert fallback.is_available() is False
    assert fallback.extract("<html></html>") is None


def test_gemini_health_check_uses_chat_api():
    class FakeResponse:
        text = "OK"

    class FakeChat:
        def send_message(self, message):
            assert message == "Reply with the single word OK."
            return FakeResponse()

    class FakeChats:
        def create(self, model):
            assert model == "test-model"
            return FakeChat()

    class FakeClient:
        chats = FakeChats()

    fallback = GeminiFallback(api_key=None, model="test-model")
    fallback._client = FakeClient()

    ok, message = fallback.health_check()

    assert ok is True
    assert "OK" in message
