from playwright.async_api import async_playwright, Browser, Playwright
from typing import Optional
from contextlib import asynccontextmanager
from fastapi import FastAPI

class BrowserManager:
    playwright_instance: Optional[Playwright] = None
    browser_instance: Optional[Browser] = None

    @classmethod
    async def start(cls):
        print("Starting Playwright Headless Browser...")
        cls.playwright_instance = await async_playwright().start()
        cls.browser_instance = await cls.playwright_instance.chromium.launch(headless=True)
        return cls.browser_instance

    @classmethod
    async def stop(cls):
        print("Shutting down Playwright Headless Browser...")
        if cls.browser_instance:
            await cls.browser_instance.close()
        if cls.playwright_instance:
            await cls.playwright_instance.stop()

    @classmethod
    def get_browser(cls) -> Optional[Browser]:
        return cls.browser_instance

@asynccontextmanager
async def lifespan(app: FastAPI):
    await BrowserManager.start()
    yield
    await BrowserManager.stop()
