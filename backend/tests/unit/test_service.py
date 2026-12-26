import asyncio
import threading
import unittest

from backend.app.config import Settings
from backend.app.errors import APIError
from backend.app.middleware import RateLimiter
from backend.app.schemas import AnalyzeRequest
from backend.app.services.inference import InferenceService
from backend.tests.support import StubEngine


class ConfigurationAndRateTests(unittest.TestCase):
    def test_limits_and_explicit_origins(self):
        self.assertEqual(Settings().max_text_characters, 100000)
        for origin in ["*", "https://example.com/path", "https://user:pass@example.com"]:
            with self.assertRaises(ValueError):
                Settings(cors_origins=(origin,))
        with self.assertRaises(ValueError):
            Settings(inference_timeout_seconds=0)

    def test_sliding_window_boundary_and_per_client_limits(self):
        clock = [0.]
        limiter = RateLimiter(2, clock=lambda: clock[0])
        self.assertIsNone(limiter.check("a"))
        self.assertIsNone(limiter.check("a"))
        self.assertEqual(limiter.check("a"), 60)
        self.assertIsNone(limiter.check("b"))
        clock[0] = 59.5
        self.assertEqual(limiter.check("a"), 1)
        clock[0] = 60.
        self.assertIsNone(limiter.check("a"))


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_startup_loads_once_and_metadata_matches_limits(self):
        engine, loaded = StubEngine(), []

        def factory():
            loaded.append(True)
            return engine

        service = InferenceService(Settings(max_text_characters=32), factory)
        await service.start()
        try:
            for _ in range(2):
                await service.analyze(AnalyzeRequest(text="hello", input_type="article"))
            self.assertEqual(len(loaded), 1)
            self.assertEqual(len(engine.calls), 2)
            self.assertEqual(service.catalogue().models[0].input_limits.max_text_characters, 32)
        finally:
            await service.close()

    async def test_timeout_keeps_slot_until_thread_finishes_then_recovers(self):
        started, release = threading.Event(), threading.Event()

        class BlockingEngine(StubEngine):
            def analyze(self, *args, **kwargs):
                started.set()
                release.wait(3)
                return super().analyze(*args, **kwargs)

        service = InferenceService(Settings(inference_timeout_seconds=.05), BlockingEngine)
        await service.start()
        payload = AnalyzeRequest(text="hello", input_type="article")
        try:
            pending = asyncio.create_task(service.analyze(payload))
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            with self.assertRaises(APIError) as caught:
                await pending
            self.assertEqual(caught.exception.status, 504)
            with self.assertRaises(APIError) as busy:
                await service.analyze(payload)
            self.assertEqual(busy.exception.code, "service_busy")
            running = service._task
            release.set()
            await asyncio.wait_for(asyncio.shield(running), 1)
            result = await service.analyze(payload)
            self.assertEqual(result.prediction, "fake")
        finally:
            release.set()
            await service.close()

    async def test_concurrent_requests_do_not_enter_adapter_together(self):
        started, release = threading.Event(), threading.Event()

        class BlockingEngine(StubEngine):
            def analyze(self, *args, **kwargs):
                started.set()
                release.wait(3)
                return super().analyze(*args, **kwargs)

        service = InferenceService(Settings(), BlockingEngine)
        await service.start()
        payload = AnalyzeRequest(text="hello", input_type="article")
        first = asyncio.create_task(service.analyze(payload))
        try:
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            with self.assertRaises(APIError) as busy:
                await service.analyze(payload)
            self.assertEqual(busy.exception.code, "service_busy")
        finally:
            release.set()
            await first
            await service.close()
