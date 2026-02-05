import unittest

from src.agent0.normalizer import (
    passes_location_filter,
    passes_role_filter,
    passes_experience_filter,
)


class NormalizerFilterTests(unittest.TestCase):
    def test_location_filter(self) -> None:
        self.assertTrue(passes_location_filter("Los Angeles, CA"))
        self.assertTrue(passes_location_filter("San Diego"))
        self.assertTrue(passes_location_filter("Remote (CA)"))
        self.assertFalse(passes_location_filter("New York, NY"))

    def test_role_filter(self) -> None:
        self.assertTrue(passes_role_filter("Backend Engineer"))
        self.assertTrue(passes_role_filter("Platform"))
        self.assertFalse(passes_role_filter("Account Executive"))

    def test_experience_filter(self) -> None:
        self.assertTrue(passes_experience_filter("Software Engineer"))
        self.assertTrue(passes_experience_filter("Senior Software Engineer"))


if __name__ == "__main__":
    unittest.main()
