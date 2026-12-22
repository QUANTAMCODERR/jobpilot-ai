from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

BLOCKER_MARKERS = (
    "captcha",
    "recaptcha",
    "hcaptcha",
    "verify you are human",
    "cf-challenge",
    "enter otp",
    "sign in to apply",
    "log in to continue",
)


async def inspect_application_page(
    application_url: str,
    enabled: bool = False,
) -> dict[str, Any]:
    if not enabled:
        return {
            "prep_mode": "assisted_preview",
            "page_title": None,
            "detected_form_fields": [],
            "blocker_reason": None,
        }

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {
            "prep_mode": "assisted_preview",
            "page_title": None,
            "detected_form_fields": [],
            "blocker_reason": None,
        }

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context()
            page = await context.new_page()
            await page.goto(application_url, wait_until="domcontentloaded", timeout=10000)

            page_title = (await page.title()) or None
            html_lower = (await page.content()).lower()

            blocker_reason: str | None = None
            if any(marker in html_lower for marker in BLOCKER_MARKERS):
                blocker_reason = (
                    "Access restriction (login, OTP, or CAPTCHA) detected. "
                    "JobPilot AI never bypasses security controls — please complete submission manually after approval."
                )

            detected_fields = await page.evaluate(
                """() => {
                    const els = Array.from(document.querySelectorAll('input, textarea, select'));
                    return els.slice(0, 15).map(el => {
                        const type = el.getAttribute('type') || el.tagName.toLowerCase();
                        const label = el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('name') || el.id || type;
                        return `${label} (${type})`;
                    });
                }"""
            )
            await browser.close()

            return {
                "prep_mode": "playwright_inspected",
                "page_title": page_title,
                "detected_form_fields": list(dict.fromkeys(detected_fields or [])),
                "blocker_reason": blocker_reason,
            }
    except Exception as exc:
        logger.warning("Playwright inspection fallback for %s: %s", application_url, exc)
        return {
            "prep_mode": "assisted_preview",
            "page_title": None,
            "detected_form_fields": [],
            "blocker_reason": None,
        }