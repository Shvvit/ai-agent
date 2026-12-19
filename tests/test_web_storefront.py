from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"


class StorefrontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (WEB / "index.html").read_text(encoding="utf-8")
        cls.css = (WEB / "styles.css").read_text(encoding="utf-8")
        cls.js = (WEB / "app.js").read_text(encoding="utf-8")

    def test_assets_exist_and_are_linked_locally(self):
        self.assertIn('href="/styles.css"', self.html)
        self.assertIn('src="/app.js"', self.html)
        self.assertTrue((WEB / "styles.css").is_file())
        self.assertTrue((WEB / "app.js").is_file())

    def test_service_catalog_and_questionnaire_exist(self):
        for service in ("website", "app", "automation"):
            self.assertIn(f'data-service="{service}"', self.html)
            self.assertIn(f'value="{service}"', self.html)
        self.assertIn('id="order-form"', self.html)
        self.assertIn('id="service-options"', self.html)
        self.assertIn('id="service-extra-fields"', self.html)
        for key in ("pages", "features", "users", "workflow", "current_tools", "trigger"):
            self.assertIn(key, self.js)
        self.assertIn('id="project-complexity"', self.html)
        self.assertIn('advanced:1.5', self.js)
        self.assertIn('Wyślij zapytanie', self.js)

    def test_multiple_design_styles_and_preview_exist(self):
        for style in ("modern", "elegant", "bold", "friendly"):
            self.assertIn(f'data-style="{style}"', self.html)
        self.assertIn('id="style-preview"', self.html)
        self.assertIn("data-style=elegant", self.css)
        self.assertIn("data-style=bold", self.css)
        self.assertIn("data-style=friendly", self.css)

    def test_reference_image_upload_is_limited_and_private(self):
        self.assertIn('accept="image/png,image/jpeg,image/webp"', self.html)
        self.assertIn("URL.createObjectURL(file)", self.js)
        self.assertIn("URL.revokeObjectURL(imageUrl)", self.js)
        self.assertIn("file.size > 5 * 1024 * 1024", self.js)
        self.assertIn("PNG, JPG lub WebP do 5 MB", self.html)
        self.assertIn("lokalnego podglądu", self.html)
        self.assertIn("nie jest wysyłany", self.html)
        self.assertNotIn('"/api/orders/" + result.id + "/reference"', self.js)

    def test_form_submits_quote_request_and_optional_reference_without_payments(self):
        self.assertIn('fetch("/api/orders"', self.js)
        self.assertIn('credentials: "same-origin"', self.js)
        self.assertIn("reference-image", self.html)
        self.assertIn('sessionStorage.getItem("astra_csrf")', self.js)
        self.assertIn('"X-CSRF-Token"', self.js)
        self.assertIn("if (!sessionStorage.getItem(\"astra_csrf\"))", self.js)
        self.assertIn('"/api/cloud/public-leads"', self.js)
        self.assertIn('const endpoint = sessionStorage.getItem("astra_csrf") ? "/api/orders" : "/api/cloud/public-leads"', self.js)
        self.assertNotIn("mail.google.com", self.js)
        self.assertNotIn("mailto:", self.js)
        self.assertNotIn("email-draft-link", self.js)
        self.assertIn('id="leads-card"', (ROOT / "web" / "panel.html").read_text(encoding="utf-8"))
        self.assertIn('api("/api/cloud/leads")', (ROOT / "web" / "panel.js").read_text(encoding="utf-8"))
        self.assertIn('sessionStorage.setItem("astra_return_to", "/zamowienie/")', self.js)
        self.assertNotIn('headers: {"Content-Type": referenceFile.type}', self.js)
        self.assertNotIn("checkout", self.html.lower())
        self.assertIn("Płatności zostaną dodane dopiero", self.html)
        self.assertNotIn("fonts.googleapis.com", self.css)
        self.assertIn("Wyślij zapytanie", self.js)
        self.assertNotIn("mail.google.com", self.js)
        self.assertNotIn("mailto:", self.js)
        self.assertNotIn('id="email-draft-link"', self.html)

    def test_mobile_menu_and_return_navigation_are_available_without_javascript(self):
        self.assertIn('<details class="mobile-menu">', self.html)
        self.assertIn('<summary class="menu-toggle"', self.html)
        self.assertIn('class="mobile-panel"', self.html)
        self.assertIn('href="/cloud-index.html"', self.html)
        self.assertIn('class="return-link"', self.html)
        self.assertIn('class="return-home-button"', self.html)
        self.assertIn(".mobile-menu[open] .mobile-panel{display:grid}", self.css)
        self.assertIn("@media(max-width:700px)", self.css)

    def test_form_has_basic_client_validation(self):
        self.assertIn('type="email"', self.html)
        self.assertIn('id="privacy-consent"', self.html)
        self.assertIn("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$", self.js)

    def test_responsive_and_accessibility_basics(self):
        self.assertIn('name="viewport"', self.html)
        self.assertIn('lang="pl"', self.html)
        self.assertIn('aria-live="polite"', self.html)
        self.assertRegex(self.css, r"@media\s*\(max-width:\s*560px\)")
        self.assertIn("prefers-reduced-motion", self.css)


if __name__ == "__main__":
    unittest.main()
