import time
import unittest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options


class LocalServerTest(unittest.TestCase):
    def setUp(self):
        options = Options()
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        self.driver = webdriver.Chrome(options=options)

    def tearDown(self):
        time.sleep(5)  # or use input("Press Enter to close...") to keep it open until you're done
        self.driver.quit()

    def test_access_localhost(self):
        self.driver.get("http://127.0.0.1:8000")

        print("URL:", self.driver.current_url)
        print("TITLE:", self.driver.title)
        print("BODY:", self.driver.page_source[:300])

        self.assertIn("127.0.0.1:8000", self.driver.current_url)
        self.assertNotIn("chrome-error://", self.driver.current_url)


if __name__ == "__main__":
    unittest.main()
