"""Phase 1 verification tests for RouteVana branding, design tokens, and repo skeleton."""

from __future__ import annotations

import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = ROOT / "assets" / "brand"
DESIGN_DIR = ROOT / "design_system"


class TestPhase1Deliverables(unittest.TestCase):
    def test_required_directories_exist(self) -> None:
        required_dirs = [
            "mobile/passenger_app/lib",
            "backend/app/api/v1",
            "ai_engine/models/lstm",
            "ai_engine/optimization",
            "operator_dashboard",
            "city_dashboard",
            "firebase",
            "infrastructure",
            "docs",
            "scripts",
            "assets/brand",
            "design_system",
        ]
        for rel in required_dirs:
            self.assertTrue((ROOT / rel).is_dir(), f"Missing directory: {rel}")

    def test_svg_assets_are_valid_xml(self) -> None:
        expected_svgs = [
            "routevana-mark.svg",
            "routevana-logo-primary.svg",
            "routevana-logo-light.svg",
            "routevana-logo-dark.svg",
            "routevana-app-icon.svg",
            "favicon.svg",
        ]
        for name in expected_svgs:
            path = BRAND_DIR / name
            self.assertTrue(path.is_file(), f"Missing SVG: {name}")
            tree = ET.parse(path)
            self.assertTrue(tree.getroot().tag.endswith("svg"), f"Invalid SVG root in {name}")

    def test_png_and_ico_assets(self) -> None:
        expected_sizes = {
            "routevana-mark-512.png": (512, 512),
            "routevana-app-icon-1024.png": (1024, 1024),
            "routevana-app-icon-512.png": (512, 512),
            "routevana-app-icon-192.png": (192, 192),
            "favicon-32.png": (32, 32),
            "favicon-16.png": (16, 16),
        }
        for name, size in expected_sizes.items():
            path = BRAND_DIR / name
            self.assertTrue(path.is_file(), f"Missing PNG: {name}")
            with Image.open(path) as img:
                self.assertEqual(img.size, size, f"Unexpected dimensions for {name}")

        ico_path = BRAND_DIR / "favicon.ico"
        self.assertTrue(ico_path.is_file(), "Missing favicon.ico")
        with Image.open(ico_path) as ico:
            self.assertEqual(ico.format, "ICO")

    def test_design_tokens_match_brand_palette(self) -> None:
        tokens = json.loads((DESIGN_DIR / "tokens.json").read_text(encoding="utf-8"))
        self.assertEqual(tokens["brand"]["name"], "RouteVana")
        self.assertEqual(tokens["color"]["deepForest"], "#102D2B")
        self.assertEqual(tokens["color"]["ecoGreen"], "#25B779")
        self.assertEqual(tokens["color"]["mobilityBlue"], "#173B65")
        self.assertEqual(tokens["color"]["cloudMist"], "#F2F6F4")
        self.assertEqual(tokens["color"]["white"], "#FFFFFF")
        self.assertEqual(tokens["typography"]["headingFont"], "Space Grotesk")
        self.assertEqual(tokens["typography"]["bodyFont"], "Inter")

    def test_env_example_has_no_real_secrets(self) -> None:
        env_text = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("QR_SIGNING_SECRET=replace-with-strong-random-secret", env_text)
        self.assertIn("GPS_SIMULATOR_ENABLED=true", env_text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
