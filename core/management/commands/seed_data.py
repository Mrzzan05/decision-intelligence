from decimal import Decimal
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import UserPreference
from catalog.models import Category, Criteria, Product, SavedProduct
from journal.models import DecisionEntry
from reviews.models import Review, ReviewScore

User = get_user_model()

REVIEWER_PERSPECTIVES = [
    "Used daily for university coursework and heavy multitasking over the past 4 months.",
    "Tested alongside two competing models before settling on this one.",
    "Impressed by real-world consistency compared to marketing benchmarks.",
    "Solid overall experience; trade-offs are manageable depending on your priorities.",
    "Long-term owner review after several months of daily carry and travel.",
]


class Command(BaseCommand):
    help = "Seed 4 categories (40 real-world products) and 200 demo reviews. Use --reset to purge obsolete criteria."

    def add_arguments(self, parser) -> None:
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Optional: remove obsolete criteria not in the seed definition before seeding.",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Allow running seed_data even when DEBUG=False.",
        )

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        if not settings.DEBUG and not options.get("force"):
            raise CommandError(
                "Refusing to seed demo data and default admin credentials when DEBUG=False. "
                "Pass --force if you intentionally want to seed this environment."
            )

        admin_user, created = User.objects.get_or_create(
            email="admin@example.com",
            defaults={"username": "admin", "first_name": "Mehrsan", "is_staff": True, "is_superuser": True},
        )
        if created:
            admin_user.set_password("admin1234")
            admin_user.save()

        buyer_profiles = [
            ("buyer1@example.com", "arash_dev", "Arash K. (CS Student)"),
            ("buyer2@example.com", "sara_design", "Sara M. (UI Designer)"),
            ("buyer3@example.com", "kian_ai", "Kian R. (ML Engineer)"),
            ("buyer4@example.com", "nima_photo", "Nima T. (Tech Analyst)"),
            ("buyer5@example.com", "elena_daily", "Elena V. (Power User)"),
        ]
        reviewers = []
        for email, uname, fname in buyer_profiles:
            u, _ = User.objects.update_or_create(
                email=email,
                defaults={"username": uname, "first_name": fname},
            )
            reviewers.append(u)

        # =========================================================================
        # CATEGORY 1: LAPTOPS & ULTRABOOKS (12 Real Models)
        # =========================================================================
        laptop_schema = [
            {"key": "cpu", "label": "Processor (CPU)", "unit": "", "higher_is_better": None, "group": "Compute & AI"},
            {"key": "gpu", "label": "Graphics (GPU)", "unit": "", "higher_is_better": None, "group": "Compute & AI"},
            {"key": "geekbench_multi", "label": "Geekbench 6 Multi-Core", "unit": "pts", "higher_is_better": True, "group": "Benchmarks"},
            {"key": "gpu_tflops", "label": "GPU Compute Power", "unit": "TFLOPS", "higher_is_better": True, "group": "Benchmarks"},
            {"key": "ram_gb", "label": "Memory (RAM)", "unit": "GB", "higher_is_better": True, "group": "Memory & Storage"},
            {"key": "storage_gb", "label": "NVMe SSD", "unit": "GB", "higher_is_better": True, "group": "Memory & Storage"},
            {"key": "display_hz", "label": "Display Refresh Rate", "unit": "Hz", "higher_is_better": True, "group": "Display & Chassis"},
            {"key": "battery_wh", "label": "Battery Capacity", "unit": "Wh", "higher_is_better": True, "group": "Mobility"},
            {"key": "weight_kg", "label": "Weight", "unit": "kg", "higher_is_better": False, "group": "Mobility"},
        ]

        laptops, _ = Category.objects.update_or_create(
            slug="laptops",
            defaults={
                "name": "Laptops & Ultrabooks",
                "spec_schema": laptop_schema,
                "presets": {
                    "gamer": {
                        "label": "AI & Gaming Power",
                        "weights": {"GPU & AI Performance": 10, "Cooling & Thermals": 9, "Display & Build Quality": 8, "Battery Life": 3, "Portability": 3},
                    },
                    "traveler": {
                        "label": "Ultrabook & Study",
                        "weights": {"Battery Life": 10, "Portability": 10, "Display & Build Quality": 8, "Cooling & Thermals": 6, "GPU & AI Performance": 3},
                    },
                    "creator": {
                        "label": "Content Creator",
                        "weights": {"Display & Build Quality": 10, "GPU & AI Performance": 9, "Battery Life": 7, "Portability": 7, "Cooling & Thermals": 8},
                    },
                    "daily": {
                        "label": "Balanced Daily",
                        "weights": {"Battery Life": 7, "Portability": 7, "Cooling & Thermals": 7, "GPU & AI Performance": 7, "Display & Build Quality": 7},
                    },
                },
            },
        )

        UserPreference.objects.update_or_create(
            user=admin_user,
            defaults={"preferred_category": laptops, "default_budget": Decimal("1450.00")},
        )

        c_gpu, _ = Criteria.objects.get_or_create(category=laptops, name="GPU & AI Performance")
        c_bat, _ = Criteria.objects.get_or_create(category=laptops, name="Battery Life")
        c_therm, _ = Criteria.objects.get_or_create(category=laptops, name="Cooling & Thermals")
        c_port, _ = Criteria.objects.get_or_create(category=laptops, name="Portability")
        c_disp, _ = Criteria.objects.get_or_create(category=laptops, name="Display & Build Quality")
        c_fan_noise, _ = Criteria.objects.update_or_create(
            category=laptops, name="Fan Acoustics Under Load", defaults={"parent": c_therm}
        )
        laptop_criteria_ids = {c_gpu.id, c_bat.id, c_therm.id, c_port.id, c_disp.id, c_fan_noise.id}

        laptop_catalog = [
            {
                "slug": "lenovo-loq-15irh8",
                "brand": "Lenovo",
                "name": "LOQ 15IRH8",
                "price": "950.00",
                "description": "Best-value engineering & gaming laptop with dedicated RTX 4050 CUDA cores and high-airflow cooling.",
                "specs": {"cpu": "Intel Core i7-13620H", "gpu": "NVIDIA RTX 4050 6GB", "geekbench_multi": 12450, "gpu_tflops": 11.5, "ram_gb": 16, "storage_gb": 512, "display_hz": 144, "battery_wh": 60, "weight_kg": 2.4},
                "pros": "Full-powered RTX 4050 for local LLMs and gaming; sturdy military-grade chassis.",
                "cons": "Heavy 2.4kg body and 5-hour unplugged battery life.",
                "scores": [
                    {c_gpu: 9, c_bat: 5, c_therm: 9, c_port: 5, c_disp: 7, c_fan_noise: 9},
                    {c_gpu: 9, c_bat: 4, c_therm: 8, c_port: 6, c_disp: 7, c_fan_noise: 4},
                    {c_gpu: 9, c_bat: 5, c_therm: 9, c_port: 5, c_disp: 8, c_fan_noise: 8},
                    {c_gpu: 8, c_bat: 5, c_therm: 9, c_port: 5, c_disp: 7, c_fan_noise: 4},
                    {c_gpu: 9, c_bat: 6, c_therm: 8, c_port: 6, c_disp: 7, c_fan_noise: 9},
                ],
            },
            {
                "slug": "lenovo-legion-slim-5-16",
                "brand": "Lenovo",
                "name": "Legion Slim 5 16 (Gen 9)",
                "price": "1399.00",
                "description": "Enthusiast RTX 4060 workstation/gaming hybrid with ColdFront hyper-chamber thermal engineering.",
                "specs": {"cpu": "AMD Ryzen 7 8845HS", "gpu": "NVIDIA RTX 4060 8GB", "geekbench_multi": 13100, "gpu_tflops": 15.1, "ram_gb": 16, "storage_gb": 1024, "display_hz": 165, "battery_wh": 80, "weight_kg": 2.3},
                "pros": "8GB VRAM RTX 4060 crushes 3D rendering and AI training; 165Hz 1600p screen.",
                "cons": "Bulky 230W power adapter required for peak turbo mode.",
                "scores": [
                    {c_gpu: 10, c_bat: 6, c_therm: 9, c_port: 6, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 9, c_bat: 6, c_therm: 9, c_port: 6, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 10, c_bat: 7, c_therm: 9, c_port: 5, c_disp: 8, c_fan_noise: 7},
                    {c_gpu: 10, c_bat: 6, c_therm: 9, c_port: 6, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 9, c_bat: 6, c_therm: 10, c_port: 6, c_disp: 9, c_fan_noise: 8},
                ],
            },
            {
                "slug": "thinkpad-x1-carbon",
                "brand": "Lenovo",
                "name": "ThinkPad X1 Carbon Gen 11",
                "price": "1650.00",
                "description": "Featherlight 1.12kg carbon-fiber executive ultrabook with legendary tactile keyboard and Linux support.",
                "specs": {"cpu": "Intel Core i7-1355U", "gpu": "Intel Iris Xe", "geekbench_multi": 9850, "gpu_tflops": 2.1, "ram_gb": 32, "storage_gb": 512, "display_hz": 60, "battery_wh": 57, "weight_kg": 1.12},
                "pros": "Unrivaled typing comfort, 1.12kg weight, and out-of-the-box Debian/Arch Linux compatibility.",
                "cons": "Integrated Iris Xe GPU is unsuitable for heavy gaming or local LLM training.",
                "scores": [
                    {c_gpu: 4, c_bat: 9, c_therm: 7, c_port: 10, c_disp: 8, c_fan_noise: 8},
                    {c_gpu: 5, c_bat: 9, c_therm: 7, c_port: 10, c_disp: 8, c_fan_noise: 8},
                    {c_gpu: 4, c_bat: 8, c_therm: 8, c_port: 10, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 4, c_bat: 9, c_therm: 7, c_port: 10, c_disp: 8, c_fan_noise: 8},
                    {c_gpu: 5, c_bat: 9, c_therm: 7, c_port: 10, c_disp: 8, c_fan_noise: 8},
                ],
            },
            {
                "slug": "macbook-air-m3",
                "brand": "Apple",
                "name": "MacBook Air 15 (M3)",
                "price": "1299.00",
                "description": "Fanless Apple Silicon ultrabook delivering 18-hour real-world battery endurance and zero acoustic noise.",
                "specs": {"cpu": "Apple M3 (8-Core)", "gpu": "10-Core Apple GPU", "geekbench_multi": 12150, "gpu_tflops": 4.1, "ram_gb": 16, "storage_gb": 512, "display_hz": 60, "battery_wh": 66, "weight_kg": 1.51},
                "pros": "Completely silent fanless design, 18-hour battery life, and high unified memory bandwidth.",
                "cons": "60Hz display refresh rate and thermal throttling under 30-minute sustained rendering.",
                "scores": [
                    {c_gpu: 7, c_bat: 10, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 10},
                    {c_gpu: 7, c_bat: 10, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 10},
                    {c_gpu: 8, c_bat: 9, c_therm: 8, c_port: 9, c_disp: 8, c_fan_noise: 10},
                    {c_gpu: 7, c_bat: 10, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 10},
                    {c_gpu: 7, c_bat: 10, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 10},
                ],
            },
            {
                "slug": "macbook-pro-14-m3-pro",
                "brand": "Apple",
                "name": "MacBook Pro 14 (M3 Pro)",
                "price": "1999.00",
                "description": "Pro-grade Mini-LED 120Hz workstation with active cooling and class-leading efficiency per watt.",
                "specs": {"cpu": "Apple M3 Pro (12-Core)", "gpu": "18-Core Apple GPU", "geekbench_multi": 15250, "gpu_tflops": 7.4, "ram_gb": 18, "storage_gb": 512, "display_hz": 120, "battery_wh": 72, "weight_kg": 1.61},
                "pros": "1600-nit Liquid Retina XDR 120Hz screen, whisper-quiet fans, and 16-hour battery.",
                "cons": "High entry price and soldered storage/RAM.",
                "scores": [
                    {c_gpu: 9, c_bat: 10, c_therm: 9, c_port: 8, c_disp: 10, c_fan_noise: 9},
                    {c_gpu: 9, c_bat: 9, c_therm: 9, c_port: 8, c_disp: 10, c_fan_noise: 10},
                    {c_gpu: 8, c_bat: 10, c_therm: 9, c_port: 8, c_disp: 10, c_fan_noise: 9},
                    {c_gpu: 9, c_bat: 9, c_therm: 9, c_port: 8, c_disp: 10, c_fan_noise: 9},
                    {c_gpu: 9, c_bat: 10, c_therm: 9, c_port: 8, c_disp: 10, c_fan_noise: 9},
                ],
            },
            {
                "slug": "asus-rog-zephyrus-g14-2024",
                "brand": "ASUS",
                "name": "ROG Zephyrus G14 OLED (2024)",
                "price": "1599.00",
                "description": "CNC-milled aluminum 14-inch gaming & creator powerhouse with 3K 120Hz Nebula OLED display.",
                "specs": {"cpu": "AMD Ryzen 9 8945HS", "gpu": "NVIDIA RTX 4060 8GB", "geekbench_multi": 12900, "gpu_tflops": 14.2, "ram_gb": 16, "storage_gb": 1024, "display_hz": 120, "battery_wh": 73, "weight_kg": 1.50},
                "pros": "Stunning 120Hz OLED panel and RTX 4060 packed into an ultra-portable 1.5kg CNC aluminum shell.",
                "cons": "Soldered RAM on 2024 model and keyboard deck gets warm during gaming.",
                "scores": [
                    {c_gpu: 9, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 10, c_fan_noise: 8},
                    {c_gpu: 9, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 10, c_fan_noise: 4},
                    {c_gpu: 9, c_bat: 7, c_therm: 8, c_port: 9, c_disp: 10, c_fan_noise: 8},
                    {c_gpu: 9, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 10, c_fan_noise: 4},
                    {c_gpu: 9, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 10, c_fan_noise: 9},
                ],
            },
            {
                "slug": "asus-zenbook-14-oled",
                "brand": "ASUS",
                "name": "Zenbook 14 OLED (UX3405)",
                "price": "1099.00",
                "description": "Sleek Intel Core Ultra 7 ultrabook offering 3K OLED visuals and 75Wh battery at an accessible price.",
                "specs": {"cpu": "Intel Core Ultra 7 155H", "gpu": "Intel Arc Graphics", "geekbench_multi": 11800, "gpu_tflops": 4.2, "ram_gb": 16, "storage_gb": 1024, "display_hz": 120, "battery_wh": 75, "weight_kg": 1.28},
                "pros": "Vibrant 120Hz OLED screen, large 75Wh battery in a 1.28kg body, great value.",
                "cons": "Glossy screen reflects overhead lights.",
                "scores": [
                    {c_gpu: 6, c_bat: 9, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 6, c_bat: 9, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 7, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 6, c_bat: 9, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 6, c_bat: 9, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 8},
                ],
            },
            {
                "slug": "dell-xps-14-9440",
                "brand": "Dell",
                "name": "XPS 14 (9440)",
                "price": "1699.00",
                "description": "Futuristic machined-aluminum laptop with edge-to-edge InfinityEdge display and seamless glass touchpad.",
                "specs": {"cpu": "Intel Core Ultra 7 155H", "gpu": "NVIDIA RTX 4050 6GB", "geekbench_multi": 12100, "gpu_tflops": 9.8, "ram_gb": 16, "storage_gb": 512, "display_hz": 120, "battery_wh": 69, "weight_kg": 1.68},
                "pros": "Iconic industrial design, crisp display, and optional low-wattage RTX 4050.",
                "cons": "Capacitive touch function row is divisive among developers; expensive.",
                "scores": [
                    {c_gpu: 7, c_bat: 8, c_therm: 7, c_port: 8, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 8, c_bat: 7, c_therm: 6, c_port: 8, c_disp: 10, c_fan_noise: 8},
                    {c_gpu: 7, c_bat: 8, c_therm: 7, c_port: 8, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 7, c_bat: 8, c_therm: 7, c_port: 8, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 8, c_bat: 7, c_therm: 7, c_port: 8, c_disp: 9, c_fan_noise: 8},
                ],
            },
            {
                "slug": "hp-spectre-x360-14",
                "brand": "HP",
                "name": "Spectre x360 14 (2024)",
                "price": "1449.00",
                "description": "Versatile 2-in-1 convertible with 2.8K IMAX OLED touch screen, stylus support, and 9MP webcam.",
                "specs": {"cpu": "Intel Core Ultra 7 155H", "gpu": "Intel Arc Graphics", "geekbench_multi": 11650, "gpu_tflops": 4.0, "ram_gb": 16, "storage_gb": 1024, "display_hz": 120, "battery_wh": 68, "weight_kg": 1.44},
                "pros": "360-degree hinge with included pen, best webcam and speakers in Windows class.",
                "cons": "Limited port selection on the chassis sides.",
                "scores": [
                    {c_gpu: 6, c_bat: 8, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 6, c_bat: 8, c_therm: 8, c_port: 8, c_disp: 9, c_fan_noise: 9},
                    {c_gpu: 6, c_bat: 9, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 7, c_bat: 8, c_therm: 8, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 6, c_bat: 8, c_therm: 8, c_port: 9, c_disp: 10, c_fan_noise: 8},
                ],
            },
            {
                "slug": "hp-victus-16-rtx4060",
                "brand": "HP",
                "name": "Victus 16 (2024)",
                "price": "899.00",
                "description": "Budget-friendly 16-inch gaming laptop delivering desktop-class CPU and RTX 4060 graphics.",
                "specs": {"cpu": "Intel Core i5-13500HX", "gpu": "NVIDIA RTX 4060 8GB", "geekbench_multi": 11900, "gpu_tflops": 14.5, "ram_gb": 16, "storage_gb": 512, "display_hz": 144, "battery_wh": 70, "weight_kg": 2.35},
                "pros": "Unbeatable RTX 4060 price-to-performance ratio under USD 900.",
                "cons": "Plastic build with noticeable screen wobble and dim 250-nit panel.",
                "scores": [
                    {c_gpu: 9, c_bat: 5, c_therm: 8, c_port: 5, c_disp: 5, c_fan_noise: 6},
                    {c_gpu: 9, c_bat: 6, c_therm: 8, c_port: 5, c_disp: 6, c_fan_noise: 6},
                    {c_gpu: 9, c_bat: 5, c_therm: 7, c_port: 5, c_disp: 5, c_fan_noise: 5},
                    {c_gpu: 9, c_bat: 5, c_therm: 8, c_port: 5, c_disp: 6, c_fan_noise: 6},
                    {c_gpu: 8, c_bat: 5, c_therm: 8, c_port: 5, c_disp: 5, c_fan_noise: 6},
                ],
            },
            {
                "slug": "msi-stealth-16-ai-studio",
                "brand": "MSI",
                "name": "Stealth 16 AI Studio",
                "price": "1899.00",
                "description": "Magnesium-aluminum creator & gaming flagship featuring RTX 4070, 32GB RAM, and a massive 99Wh battery.",
                "specs": {"cpu": "Intel Core Ultra 9 185H", "gpu": "NVIDIA RTX 4070 8GB", "geekbench_multi": 13900, "gpu_tflops": 18.4, "ram_gb": 32, "storage_gb": 1024, "display_hz": 240, "battery_wh": 99, "weight_kg": 1.99},
                "pros": "Top-tier RTX 4070 with 32GB upgradeable RAM, 240Hz panel, and flight-max 99Wh battery.",
                "cons": "Audible fan ramp under full GPU load; premium price tag.",
                "scores": [
                    {c_gpu: 10, c_bat: 8, c_therm: 8, c_port: 7, c_disp: 9, c_fan_noise: 6},
                    {c_gpu: 10, c_bat: 7, c_therm: 8, c_port: 7, c_disp: 9, c_fan_noise: 5},
                    {c_gpu: 10, c_bat: 8, c_therm: 9, c_port: 7, c_disp: 9, c_fan_noise: 6},
                    {c_gpu: 9, c_bat: 8, c_therm: 8, c_port: 8, c_disp: 9, c_fan_noise: 6},
                    {c_gpu: 10, c_bat: 8, c_therm: 8, c_port: 7, c_disp: 9, c_fan_noise: 5},
                ],
            },
            {
                "slug": "acer-swift-go-14-oled",
                "brand": "Acer",
                "name": "Swift Go 14 OLED",
                "price": "799.00",
                "description": "Budget-conscious 1.32kg student ultrabook with crisp 2.8K 90Hz OLED screen and dual Thunderbolt 4 ports.",
                "specs": {"cpu": "Intel Core Ultra 7 155H", "gpu": "Intel Arc Graphics", "geekbench_multi": 11400, "gpu_tflops": 4.0, "ram_gb": 16, "storage_gb": 512, "display_hz": 90, "battery_wh": 65, "weight_kg": 1.32},
                "pros": "2.8K OLED display and generous port selection (HDMI + microSD + 2x USB4) under USD 800.",
                "cons": "Speakers sound thin and battery falls behind MacBook Air.",
                "scores": [
                    {c_gpu: 6, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 6, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 8, c_fan_noise: 7},
                    {c_gpu: 6, c_bat: 7, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 8},
                    {c_gpu: 6, c_bat: 8, c_therm: 7, c_port: 9, c_disp: 9, c_fan_noise: 7},
                    {c_gpu: 6, c_bat: 8, c_therm: 8, c_port: 9, c_disp: 8, c_fan_noise: 7},
                ],
            },
        ]

        # =========================================================================
        # CATEGORY 2: SMARTPHONES (12 Real Models)
        # =========================================================================
        phone_schema = [
            {"key": "chip", "label": "SoC Processor", "unit": "", "higher_is_better": None, "group": "Performance & Benchmarks"},
            {"key": "antutu_v10", "label": "AnTuTu v10 Score", "unit": "pts", "higher_is_better": True, "group": "Performance & Benchmarks"},
            {"key": "ram_gb", "label": "RAM", "unit": "GB", "higher_is_better": True, "group": "Memory & Storage"},
            {"key": "storage_gb", "label": "Internal Storage", "unit": "GB", "higher_is_better": True, "group": "Memory & Storage"},
            {"key": "main_camera_mp", "label": "Main Camera Sensor", "unit": "MP", "higher_is_better": True, "group": "Camera Hardware"},
            {"key": "peak_nits", "label": "Peak Display Brightness", "unit": "nits", "higher_is_better": True, "group": "Display & Design"},
            {"key": "battery_mah", "label": "Battery Capacity", "unit": "mAh", "higher_is_better": True, "group": "Battery Endurance"},
            {"key": "charging_w", "label": "Fast Wired Charging", "unit": "W", "higher_is_better": True, "group": "Battery Endurance"},
            {"key": "weight_g", "label": "Weight", "unit": "g", "higher_is_better": False, "group": "Display & Design"},
        ]

        phones, _ = Category.objects.update_or_create(
            slug="smartphones",
            defaults={
                "name": "Flagship & Value Smartphones",
                "spec_schema": phone_schema,
                "presets": {
                    "photographer": {
                        "label": "Pro Photographer",
                        "weights": {"Camera System": 10, "Display Quality": 9, "Performance & Gaming": 6, "Battery Endurance": 6, "Software & Value": 6},
                    },
                    "gamer": {
                        "label": "Mobile Gamer & Power",
                        "weights": {"Performance & Gaming": 10, "Battery Endurance": 9, "Display Quality": 9, "Camera System": 5, "Software & Value": 7},
                    },
                    "value": {
                        "label": "Smart Value Buyer",
                        "weights": {"Software & Value": 10, "Battery Endurance": 9, "Display Quality": 8, "Performance & Gaming": 7, "Camera System": 7},
                    },
                },
            },
        )

        p_cam, _ = Criteria.objects.get_or_create(category=phones, name="Camera System")
        p_lowlight, _ = Criteria.objects.update_or_create(
            category=phones, name="Low-Light & Zoom", defaults={"parent": p_cam}
        )
        p_bat, _ = Criteria.objects.get_or_create(category=phones, name="Battery Endurance")
        old_bat = Criteria.objects.filter(category=phones, name="Battery & Charging").first()
        if old_bat and old_bat.id != p_bat.id:
            for sc in ReviewScore.objects.filter(criteria=old_bat):
                ReviewScore.objects.get_or_create(
                    review=sc.review, criteria=p_bat, defaults={"score": sc.score}
                )
            old_bat.delete()
        p_disp, _ = Criteria.objects.get_or_create(category=phones, name="Display Quality")
        p_perf, _ = Criteria.objects.get_or_create(category=phones, name="Performance & Gaming")
        p_val, _ = Criteria.objects.get_or_create(category=phones, name="Software & Value")
        phone_criteria_ids = {p_cam.id, p_lowlight.id, p_bat.id, p_disp.id, p_perf.id, p_val.id}

        phone_catalog = [
            {
                "slug": "galaxy-s24-ultra",
                "brand": "Samsung",
                "name": "Galaxy S24 Ultra",
                "price": "1199.00",
                "description": "Titanium Android powerhouse with Gorilla Armor anti-reflective display, S-Pen, and 7 years of OS updates.",
                "specs": {"chip": "Snapdragon 8 Gen 3", "antutu_v10": 1820000, "ram_gb": 12, "storage_gb": 256, "main_camera_mp": 200, "peak_nits": 2600, "battery_mah": 5000, "charging_w": 45, "weight_g": 232},
                "pros": "Anti-reflective screen is game-changing outdoors; versatile 5x optical zoom and S-Pen.",
                "cons": "Boxy corners feel heavy in pocket; shutter lag on indoor moving pets.",
                "scores": [
                    {p_cam: 9, p_lowlight: 9, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 8},
                    {p_cam: 9, p_lowlight: 4, p_bat: 9, p_disp: 10, p_perf: 9, p_val: 8},
                    {p_cam: 9, p_lowlight: 8, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 7},
                    {p_cam: 9, p_lowlight: 4, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 8},
                    {p_cam: 9, p_lowlight: 9, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 8},
                ],
            },
            {
                "slug": "iphone-16-pro-max",
                "brand": "Apple",
                "name": "iPhone 16 Pro Max",
                "price": "1199.00",
                "description": "Apple flagship featuring A18 Pro silicon, 4K120 ProRes video recording, and industry-leading battery life.",
                "specs": {"chip": "Apple A18 Pro", "antutu_v10": 1780000, "ram_gb": 8, "storage_gb": 256, "main_camera_mp": 48, "peak_nits": 2000, "battery_mah": 4685, "charging_w": 30, "weight_g": 227},
                "pros": "Unrivaled video stabilization, A18 Pro single-core speed, and multi-day battery life.",
                "cons": "Slow 30W wired charging compared to Chinese flagships.",
                "scores": [
                    {p_cam: 10, p_lowlight: 9, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 7},
                    {p_cam: 9, p_lowlight: 9, p_bat: 9, p_disp: 9, p_perf: 10, p_val: 8},
                    {p_cam: 10, p_lowlight: 9, p_bat: 10, p_disp: 10, p_perf: 10, p_val: 7},
                    {p_cam: 9, p_lowlight: 9, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 7},
                    {p_cam: 10, p_lowlight: 9, p_bat: 9, p_disp: 10, p_perf: 10, p_val: 7},
                ],
            },
            {
                "slug": "xiaomi-14-ultra",
                "brand": "Xiaomi",
                "name": "14 Ultra (Leica Edition)",
                "price": "1099.00",
                "description": "Co-engineered with Leica featuring a 1-inch Sony LYT-900 main sensor, stepless variable aperture, and 90W charging.",
                "specs": {"chip": "Snapdragon 8 Gen 3", "antutu_v10": 1950000, "ram_gb": 16, "storage_gb": 512, "main_camera_mp": 50, "peak_nits": 3000, "battery_mah": 5000, "charging_w": 90, "weight_g": 220},
                "pros": "1-inch sensor delivers DSLR-like natural bokeh; blazing 90W HyperCharge.",
                "cons": "HyperOS includes pre-installed apps; massive camera bump makes phone top-heavy.",
                "scores": [
                    {p_cam: 10, p_lowlight: 10, p_bat: 8, p_disp: 9, p_perf: 10, p_val: 7},
                    {p_cam: 10, p_lowlight: 10, p_bat: 8, p_disp: 9, p_perf: 9, p_val: 7},
                    {p_cam: 10, p_lowlight: 9, p_bat: 8, p_disp: 9, p_perf: 10, p_val: 8},
                    {p_cam: 10, p_lowlight: 10, p_bat: 8, p_disp: 9, p_perf: 10, p_val: 7},
                    {p_cam: 9, p_lowlight: 10, p_bat: 8, p_disp: 9, p_perf: 10, p_val: 7},
                ],
            },
            {
                "slug": "pixel-9-pro",
                "brand": "Google",
                "name": "Pixel 9 Pro",
                "price": "999.00",
                "description": "Google AI & computational photography leader with Super Actua 3000-nit OLED and clean day-one Android updates.",
                "specs": {"chip": "Google Tensor G4", "antutu_v10": 1140000, "ram_gb": 16, "storage_gb": 256, "main_camera_mp": 50, "peak_nits": 3000, "battery_mah": 4700, "charging_w": 27, "weight_g": 199},
                "pros": "Best point-and-shoot skin tones, clean Android UI, ultra-bright 3000-nit screen.",
                "cons": "Tensor G4 raw gaming benchmark trails Snapdragon 8 Gen 3.",
                "scores": [
                    {p_cam: 10, p_lowlight: 10, p_bat: 7, p_disp: 10, p_perf: 7, p_val: 9},
                    {p_cam: 10, p_lowlight: 9, p_bat: 7, p_disp: 9, p_perf: 7, p_val: 8},
                    {p_cam: 9, p_lowlight: 10, p_bat: 8, p_disp: 10, p_perf: 7, p_val: 9},
                    {p_cam: 10, p_lowlight: 10, p_bat: 7, p_disp: 10, p_perf: 6, p_val: 9},
                    {p_cam: 10, p_lowlight: 9, p_bat: 7, p_disp: 9, p_perf: 7, p_val: 9},
                ],
            },
            {
                "slug": "oppo-find-x7-ultra",
                "brand": "Oppo",
                "name": "Find X7 Ultra",
                "price": "980.00",
                "description": "World's first dual-periscope telephoto smartphone tuned with Hasselblad Master Mode and 100W SUPERVOOC.",
                "specs": {"chip": "Snapdragon 8 Gen 3", "antutu_v10": 2010000, "ram_gb": 16, "storage_gb": 512, "main_camera_mp": 50, "peak_nits": 4500, "battery_mah": 5000, "charging_w": 100, "weight_g": 221},
                "pros": "Dual 3x and 6x periscope zoom lenses are unmatched for portraits; 100W full charge in 26 mins.",
                "cons": "Limited global carrier band availability outside Asia/Europe.",
                "scores": [
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 10, p_val: 8},
                    {p_cam: 10, p_lowlight: 9, p_bat: 9, p_disp: 9, p_perf: 10, p_val: 8},
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 9, p_val: 8},
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 10, p_val: 7},
                    {p_cam: 9, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 10, p_val: 8},
                ],
            },
            {
                "slug": "nothing-phone-2",
                "brand": "Nothing",
                "name": "Phone (2)",
                "price": "599.00",
                "description": "Distinctive transparent Glyph LED interface paired with ultra-fast, bloat-free Nothing OS and high value.",
                "specs": {"chip": "Snapdragon 8+ Gen 1", "antutu_v10": 1360000, "ram_gb": 12, "storage_gb": 256, "main_camera_mp": 50, "peak_nits": 1600, "battery_mah": 4700, "charging_w": 45, "weight_g": 201},
                "pros": "Iconic Glyph LED notifications, zero bloatware, smooth 120Hz LTPO OLED at USD 599.",
                "cons": "No dedicated optical telephoto zoom lens; average low-light camera.",
                "scores": [
                    {p_cam: 7, p_lowlight: 6, p_bat: 9, p_disp: 8, p_perf: 8, p_val: 10},
                    {p_cam: 7, p_lowlight: 5, p_bat: 8, p_disp: 8, p_perf: 8, p_val: 10},
                    {p_cam: 6, p_lowlight: 6, p_bat: 9, p_disp: 9, p_perf: 8, p_val: 9},
                    {p_cam: 7, p_lowlight: 6, p_bat: 9, p_disp: 8, p_perf: 9, p_val: 10},
                    {p_cam: 7, p_lowlight: 5, p_bat: 9, p_disp: 8, p_perf: 8, p_val: 10},
                ],
            },
            {
                "slug": "huawei-pura-70-ultra",
                "brand": "Huawei",
                "name": "Pura 70 Ultra",
                "price": "1150.00",
                "description": "Retractable 1-inch XMAGE mechanical camera lens with ultra-speed snapshot and Kunlun Glass.",
                "specs": {"chip": "Kirin 9010", "antutu_v10": 980000, "ram_gb": 16, "storage_gb": 512, "main_camera_mp": 50, "peak_nits": 2500, "battery_mah": 5200, "charging_w": 100, "weight_g": 226},
                "pros": "DXOMark chart-topping retractable 1-inch lens and macro photography; 100W charging.",
                "cons": "Kirin 9010 3D gaming speed and lack of native Google Play services polarize users.",
                "scores": [
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 7, p_val: 5},
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 6, p_val: 8},
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 7, p_val: 4},
                    {p_cam: 10, p_lowlight: 10, p_bat: 8, p_disp: 9, p_perf: 7, p_val: 9},
                    {p_cam: 10, p_lowlight: 10, p_bat: 9, p_disp: 9, p_perf: 6, p_val: 5},
                ],
            },
            {
                "slug": "samsung-galaxy-s24-fe",
                "brand": "Samsung",
                "name": "Galaxy S24 FE",
                "price": "649.00",
                "description": "Fan Edition flagship killer bringing Galaxy AI, 3x optical telephoto, and IP68 durability to mid-range budgets.",
                "specs": {"chip": "Exynos 2400e", "antutu_v10": 1610000, "ram_gb": 8, "storage_gb": 256, "main_camera_mp": 50, "peak_nits": 1900, "battery_mah": 4700, "charging_w": 25, "weight_g": 213},
                "pros": "Full Galaxy AI suite and 7-year update promise at almost half the Ultra price.",
                "cons": "25W charging is slow and screen bezels are thicker than S24+.",
                "scores": [
                    {p_cam: 8, p_lowlight: 8, p_bat: 8, p_disp: 8, p_perf: 8, p_val: 9},
                    {p_cam: 8, p_lowlight: 7, p_bat: 8, p_disp: 9, p_perf: 8, p_val: 9},
                    {p_cam: 8, p_lowlight: 8, p_bat: 7, p_disp: 8, p_perf: 9, p_val: 9},
                    {p_cam: 8, p_lowlight: 8, p_bat: 8, p_disp: 8, p_perf: 8, p_val: 10},
                    {p_cam: 8, p_lowlight: 7, p_bat: 8, p_disp: 8, p_perf: 8, p_val: 9},
                ],
            },
            {
                "slug": "iphone-16",
                "brand": "Apple",
                "name": "iPhone 16",
                "price": "799.00",
                "description": "Compact 170g iOS flagship with A18 chip, Action Button, and Camera Control.",
                "specs": {"chip": "Apple A18", "antutu_v10": 1590000, "ram_gb": 8, "storage_gb": 128, "main_camera_mp": 48, "peak_nits": 2000, "battery_mah": 3561, "charging_w": 25, "weight_g": 170},
                "pros": "Featherlight 170g comfort, flagship A18 speed, high resale value.",
                "cons": "60Hz display refresh rate feels dated at USD 799.",
                "scores": [
                    {p_cam: 8, p_lowlight: 8, p_bat: 8, p_disp: 6, p_perf: 9, p_val: 8},
                    {p_cam: 8, p_lowlight: 8, p_bat: 8, p_disp: 6, p_perf: 10, p_val: 8},
                    {p_cam: 9, p_lowlight: 8, p_bat: 8, p_disp: 5, p_perf: 9, p_val: 7},
                    {p_cam: 8, p_lowlight: 8, p_bat: 8, p_disp: 6, p_perf: 9, p_val: 8},
                    {p_cam: 8, p_lowlight: 8, p_bat: 9, p_disp: 6, p_perf: 9, p_val: 8},
                ],
            },
            {
                "slug": "xiaomi-14t-pro",
                "brand": "Xiaomi",
                "name": "14T Pro",
                "price": "749.00",
                "description": "High-refresh 144Hz AMOLED flagship killer with Dimensity 9300+ and 120W HyperCharge.",
                "specs": {"chip": "Dimensity 9300+", "antutu_v10": 2020000, "ram_gb": 12, "storage_gb": 512, "main_camera_mp": 50, "peak_nits": 4000, "battery_mah": 5000, "charging_w": 120, "weight_g": 209},
                "pros": "120W full battery charge in 19 minutes; 2M+ AnTuTu performance for USD 749.",
                "cons": "Ultrawide camera is softer than main Leica sensor.",
                "scores": [
                    {p_cam: 8, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 10},
                    {p_cam: 8, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 9},
                    {p_cam: 8, p_lowlight: 7, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 10},
                    {p_cam: 9, p_lowlight: 8, p_bat: 9, p_disp: 9, p_perf: 10, p_val: 10},
                    {p_cam: 8, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 10},
                ],
            },
            {
                "slug": "oneplus-12",
                "brand": "OnePlus",
                "name": "12",
                "price": "799.00",
                "description": "Smooth OxygenOS flagship packing a 5400mAh battery, 100W charging, and Hasselblad 3x periscope camera.",
                "specs": {"chip": "Snapdragon 8 Gen 3", "antutu_v10": 1990000, "ram_gb": 16, "storage_gb": 512, "main_camera_mp": 50, "peak_nits": 4500, "battery_mah": 5400, "charging_w": 100, "weight_g": 220},
                "pros": "Class-leading 5400mAh battery + 100W charger included in box; ultra-fluid UI.",
                "cons": "Curved screen edges cause accidental touches; IP65 instead of IP68.",
                "scores": [
                    {p_cam: 9, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 9},
                    {p_cam: 8, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 9},
                    {p_cam: 9, p_lowlight: 9, p_bat: 10, p_disp: 10, p_perf: 10, p_val: 9},
                    {p_cam: 8, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 10},
                    {p_cam: 9, p_lowlight: 8, p_bat: 10, p_disp: 9, p_perf: 10, p_val: 9},
                ],
            },
            {
                "slug": "samsung-galaxy-a55",
                "brand": "Samsung",
                "name": "Galaxy A55 5G",
                "price": "449.00",
                "description": "Aluminum-frame mid-range champion with microSD expansion, 120Hz Super AMOLED, and IP67 protection.",
                "specs": {"chip": "Exynos 1480", "antutu_v10": 725000, "ram_gb": 8, "storage_gb": 256, "main_camera_mp": 50, "peak_nits": 1000, "battery_mah": 5000, "charging_w": 25, "weight_g": 213},
                "pros": "Premium brushed metal build, microSD slot, and reliable two-day battery under USD 450.",
                "cons": "No wireless charging and heavier 3D games need medium graphics settings.",
                "scores": [
                    {p_cam: 7, p_lowlight: 7, p_bat: 9, p_disp: 8, p_perf: 7, p_val: 9},
                    {p_cam: 7, p_lowlight: 6, p_bat: 9, p_disp: 8, p_perf: 7, p_val: 10},
                    {p_cam: 8, p_lowlight: 7, p_bat: 9, p_disp: 8, p_perf: 6, p_val: 9},
                    {p_cam: 7, p_lowlight: 7, p_bat: 9, p_disp: 8, p_perf: 7, p_val: 9},
                    {p_cam: 7, p_lowlight: 7, p_bat: 8, p_disp: 8, p_perf: 7, p_val: 9},
                ],
            },
        ]

        # =========================================================================
        # CATEGORY 3: WIRELESS HEADPHONES & AUDIO (8 Real Models)
        # =========================================================================
        audio_schema = [
            {"key": "form_factor", "label": "Form Factor", "unit": "", "higher_is_better": None, "group": "Design & Fit"},
            {"key": "weight_g", "label": "Weight", "unit": "g", "higher_is_better": False, "group": "Design & Fit"},
            {"key": "anc_db", "label": "ANC Noise Reduction", "unit": "dB", "higher_is_better": True, "group": "Audio & Noise Cancelling"},
            {"key": "driver_mm", "label": "Driver Size", "unit": "mm", "higher_is_better": True, "group": "Audio & Noise Cancelling"},
            {"key": "battery_hrs", "label": "Battery Life (ANC On)", "unit": "hrs", "higher_is_better": True, "group": "Battery & Connectivity"},
            {"key": "bluetooth", "label": "Bluetooth Version", "unit": "", "higher_is_better": None, "group": "Battery & Connectivity"},
        ]

        headphones, _ = Category.objects.update_or_create(
            slug="headphones",
            defaults={
                "name": "Wireless Headphones & Audio",
                "spec_schema": audio_schema,
                "presets": {
                    "commuter": {
                        "label": "Commuter & Flights",
                        "weights": {"Active Noise Cancellation": 10, "Battery Life": 9, "Comfort & Fit": 9, "Sound Quality": 7, "Value & Connectivity": 6},
                    },
                    "audiophile": {
                        "label": "Music & Studio",
                        "weights": {"Sound Quality": 10, "Comfort & Fit": 8, "Active Noise Cancellation": 7, "Battery Life": 7, "Value & Connectivity": 6},
                    },
                    "daily": {
                        "label": "Everyday & Calls",
                        "weights": {"Comfort & Fit": 10, "Value & Connectivity": 9, "Active Noise Cancellation": 8, "Battery Life": 8, "Sound Quality": 8},
                    },
                },
            },
        )

        a_anc, _ = Criteria.objects.get_or_create(category=headphones, name="Active Noise Cancellation")
        a_calls, _ = Criteria.objects.update_or_create(
            category=headphones, name="Voice Call Clarity", defaults={"parent": a_anc}
        )
        a_sound, _ = Criteria.objects.get_or_create(category=headphones, name="Sound Quality")
        a_comfort, _ = Criteria.objects.get_or_create(category=headphones, name="Comfort & Fit")
        a_bat, _ = Criteria.objects.get_or_create(category=headphones, name="Battery Life")
        a_val, _ = Criteria.objects.get_or_create(category=headphones, name="Value & Connectivity")
        audio_criteria_ids = {a_anc.id, a_calls.id, a_sound.id, a_comfort.id, a_bat.id, a_val.id}

        audio_catalog = [
            {
                "slug": "sony-wh-1000xm5",
                "brand": "Sony",
                "name": "WH-1000XM5",
                "price": "349.00",
                "description": "Benchmark over-ear ANC headphones with 8 microphones, LDAC Hi-Res audio, and 30-hour endurance.",
                "specs": {"form_factor": "Over-Ear", "weight_g": 250, "anc_db": 42, "driver_mm": 30, "battery_hrs": 30, "bluetooth": "Bluetooth 5.2 (LDAC)"},
                "pros": "Class-leading cabin noise cancellation, crystal-clear call mics, featherlight 250g fit.",
                "cons": "Non-folding headband takes up more backpack space than XM4.",
                "scores": [
                    {a_anc: 10, a_calls: 9, a_sound: 9, a_comfort: 9, a_bat: 9, a_val: 8},
                    {a_anc: 10, a_calls: 9, a_sound: 9, a_comfort: 8, a_bat: 9, a_val: 8},
                    {a_anc: 9, a_calls: 9, a_sound: 9, a_comfort: 9, a_bat: 9, a_val: 8},
                    {a_anc: 10, a_calls: 9, a_sound: 8, a_comfort: 9, a_bat: 9, a_val: 8},
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 9, a_bat: 9, a_val: 8},
                ],
            },
            {
                "slug": "apple-airpods-pro-2",
                "brand": "Apple",
                "name": "AirPods Pro 2 (USB-C)",
                "price": "249.00",
                "description": "Pocketable H2-powered earbuds with Adaptive Transparency, spatial audio, and seamless Apple ecosystem switching.",
                "specs": {"form_factor": "In-Ear Earbuds", "weight_g": 11, "anc_db": 38, "driver_mm": 11, "battery_hrs": 30, "bluetooth": "Bluetooth 5.3 (AAC)"},
                "pros": "Unmatched Transparency mode, pocketable case with Find My speaker, strong ANC for earbuds.",
                "cons": "Lacks lossless codec support and loses ecosystem features on Android.",
                "scores": [
                    {a_anc: 9, a_calls: 9, a_sound: 8, a_comfort: 9, a_bat: 8, a_val: 9},
                    {a_anc: 9, a_calls: 9, a_sound: 9, a_comfort: 9, a_bat: 8, a_val: 8},
                    {a_anc: 9, a_calls: 8, a_sound: 8, a_comfort: 10, a_bat: 8, a_val: 9},
                    {a_anc: 9, a_calls: 9, a_sound: 8, a_comfort: 9, a_bat: 7, a_val: 8},
                    {a_anc: 9, a_calls: 9, a_sound: 8, a_comfort: 9, a_bat: 8, a_val: 9},
                ],
            },
            {
                "slug": "bose-qc-ultra",
                "brand": "Bose",
                "name": "QuietComfort Ultra",
                "price": "429.00",
                "description": "Plush luxury travel headphones combining best-in-class low-frequency ANC with Immersive Audio.",
                "specs": {"form_factor": "Over-Ear", "weight_g": 250, "anc_db": 45, "driver_mm": 35, "battery_hrs": 24, "bluetooth": "Bluetooth 5.3 (aptX Adaptive)"},
                "pros": "Strongest low-frequency engine rumble cancellation and cloud-soft ear cushions.",
                "cons": "24-hour battery trails Sennheiser; pricey at USD 429.",
                "scores": [
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 10, a_bat: 7, a_val: 7},
                    {a_anc: 10, a_calls: 8, a_sound: 8, a_comfort: 10, a_bat: 7, a_val: 7},
                    {a_anc: 10, a_calls: 7, a_sound: 9, a_comfort: 10, a_bat: 8, a_val: 6},
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 10, a_bat: 7, a_val: 7},
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 10, a_bat: 7, a_val: 7},
                ],
            },
            {
                "slug": "sennheiser-momentum-4",
                "brand": "Sennheiser",
                "name": "Momentum 4 Wireless",
                "price": "299.00",
                "description": "Audiophile-tuned wireless headphones with massive 60-hour battery life and 42mm German-engineered transducers.",
                "specs": {"form_factor": "Over-Ear", "weight_g": 293, "anc_db": 36, "driver_mm": 42, "battery_hrs": 60, "bluetooth": "Bluetooth 5.2 (aptX Adaptive)"},
                "pros": "Jaw-dropping 60-hour battery life and rich, wide soundstage for music lovers.",
                "cons": "ANC is a step behind Bose/Sony; touch controls can be overly sensitive.",
                "scores": [
                    {a_anc: 8, a_calls: 8, a_sound: 10, a_comfort: 9, a_bat: 10, a_val: 9},
                    {a_anc: 8, a_calls: 8, a_sound: 10, a_comfort: 8, a_bat: 10, a_val: 9},
                    {a_anc: 7, a_calls: 8, a_sound: 10, a_comfort: 9, a_bat: 10, a_val: 9},
                    {a_anc: 8, a_calls: 8, a_sound: 10, a_comfort: 9, a_bat: 10, a_val: 9},
                    {a_anc: 8, a_calls: 7, a_sound: 10, a_comfort: 9, a_bat: 10, a_val: 10},
                ],
            },
            {
                "slug": "samsung-galaxy-buds3-pro",
                "brand": "Samsung",
                "name": "Galaxy Buds3 Pro",
                "price": "229.00",
                "description": "Dual-amplifier planar + dynamic driver earbuds with Blade Lights and 24-bit SSC audio on Galaxy devices.",
                "specs": {"form_factor": "In-Ear Earbuds", "weight_g": 11, "anc_db": 37, "driver_mm": 10.5, "battery_hrs": 26, "bluetooth": "Bluetooth 5.4 (SSC Hi-Fi)"},
                "pros": "Crisp dual-driver treble detail, effortless pinch controls, great Galaxy integration.",
                "cons": "No standard multipoint outside the Samsung ecosystem.",
                "scores": [
                    {a_anc: 8, a_calls: 9, a_sound: 9, a_comfort: 8, a_bat: 8, a_val: 8},
                    {a_anc: 9, a_calls: 8, a_sound: 9, a_comfort: 8, a_bat: 8, a_val: 8},
                    {a_anc: 8, a_calls: 9, a_sound: 9, a_comfort: 9, a_bat: 7, a_val: 9},
                    {a_anc: 8, a_calls: 8, a_sound: 9, a_comfort: 8, a_bat: 8, a_val: 8},
                    {a_anc: 8, a_calls: 9, a_sound: 9, a_comfort: 8, a_bat: 8, a_val: 8},
                ],
            },
            {
                "slug": "apple-airpods-max-usbc",
                "brand": "Apple",
                "name": "AirPods Max (USB-C)",
                "price": "549.00",
                "description": "Anodized aluminum studio-grade over-ear headphones with breathable knit mesh canopy and lossless USB-C audio.",
                "specs": {"form_factor": "Over-Ear", "weight_g": 386, "anc_db": 43, "driver_mm": 40, "battery_hrs": 20, "bluetooth": "Bluetooth 5.0 (AAC / USB-C)"},
                "pros": "Jewelry-grade metal craftsmanship, ultra-natural Transparency mode, balanced acoustic tuning.",
                "cons": "Heavy 386g weight on long sessions, minimal Smart Case, highest price in class.",
                "scores": [
                    {a_anc: 9, a_calls: 9, a_sound: 9, a_comfort: 7, a_bat: 6, a_val: 5},
                    {a_anc: 10, a_calls: 9, a_sound: 9, a_comfort: 8, a_bat: 6, a_val: 6},
                    {a_anc: 9, a_calls: 9, a_sound: 10, a_comfort: 6, a_bat: 6, a_val: 5},
                    {a_anc: 9, a_calls: 9, a_sound: 9, a_comfort: 7, a_bat: 7, a_val: 5},
                    {a_anc: 10, a_calls: 9, a_sound: 9, a_comfort: 7, a_bat: 6, a_val: 5},
                ],
            },
            {
                "slug": "huawei-freebuds-pro-3",
                "brand": "Huawei",
                "name": "FreeBuds Pro 3",
                "price": "199.00",
                "description": "Dual-driver LDAC earbuds famed for wind-proof bone-conduction voice pickup and true dual-device multipoint.",
                "specs": {"form_factor": "In-Ear Earbuds", "weight_g": 12, "anc_db": 36, "driver_mm": 11, "battery_hrs": 22, "bluetooth": "Bluetooth 5.2 (LDAC / L2HC)"},
                "pros": "Best-in-class microphone voice isolation in windy streets; works seamlessly across OSes.",
                "cons": "Companion AI Life app requires sideloading on some Android phones.",
                "scores": [
                    {a_anc: 8, a_calls: 10, a_sound: 9, a_comfort: 8, a_bat: 7, a_val: 9},
                    {a_anc: 8, a_calls: 10, a_sound: 9, a_comfort: 9, a_bat: 7, a_val: 9},
                    {a_anc: 8, a_calls: 10, a_sound: 8, a_comfort: 8, a_bat: 8, a_val: 9},
                    {a_anc: 8, a_calls: 9, a_sound: 9, a_comfort: 8, a_bat: 7, a_val: 9},
                    {a_anc: 8, a_calls: 10, a_sound: 9, a_comfort: 8, a_bat: 7, a_val: 10},
                ],
            },
            {
                "slug": "sony-wf-1000xm5",
                "brand": "Sony",
                "name": "WF-1000XM5",
                "price": "279.00",
                "description": "Compact flagship noise-cancelling earbuds with memory-foam tips, LDAC support, and multipoint Bluetooth.",
                "specs": {"form_factor": "In-Ear Earbuds", "weight_g": 12, "anc_db": 40, "driver_mm": 8.4, "battery_hrs": 24, "bluetooth": "Bluetooth 5.3 (LDAC)"},
                "pros": "Deep passive + active noise isolation in a tiny body; punchy bass and rich EQ app.",
                "cons": "Foam ear tips wear down faster than silicone and divide users on ear comfort.",
                "scores": [
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 9, a_bat: 8, a_val: 8},
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 5, a_bat: 8, a_val: 8},
                    {a_anc: 9, a_calls: 8, a_sound: 10, a_comfort: 8, a_bat: 8, a_val: 8},
                    {a_anc: 10, a_calls: 7, a_sound: 9, a_comfort: 5, a_bat: 8, a_val: 8},
                    {a_anc: 10, a_calls: 8, a_sound: 9, a_comfort: 9, a_bat: 8, a_val: 8},
                ],
            },
        ]

        # =========================================================================
        # CATEGORY 4: TABLETS & 2-IN-1S (8 Real Models)
        # =========================================================================
        tablet_schema = [
            {"key": "chip", "label": "Processor (SoC)", "unit": "", "higher_is_better": None, "group": "Performance"},
            {"key": "ram_gb", "label": "RAM", "unit": "GB", "higher_is_better": True, "group": "Performance"},
            {"key": "storage_gb", "label": "Storage", "unit": "GB", "higher_is_better": True, "group": "Performance"},
            {"key": "screen_in", "label": "Display Size", "unit": "in", "higher_is_better": None, "group": "Display"},
            {"key": "display_hz", "label": "Refresh Rate", "unit": "Hz", "higher_is_better": True, "group": "Display"},
            {"key": "battery_mah", "label": "Battery Capacity", "unit": "mAh", "higher_is_better": True, "group": "Mobility"},
            {"key": "weight_g", "label": "Weight", "unit": "g", "higher_is_better": False, "group": "Mobility"},
        ]

        tablets, _ = Category.objects.update_or_create(
            slug="tablets",
            defaults={
                "name": "Tablets & 2-in-1s",
                "spec_schema": tablet_schema,
                "presets": {
                    "student": {
                        "label": "Student & Note-Taking",
                        "weights": {"Display & Stylus": 10, "Battery Endurance": 9, "Software & Value": 9, "Portability & Build": 8, "Performance & Multitasking": 6},
                    },
                    "artist": {
                        "label": "Digital Art & Media",
                        "weights": {"Display & Stylus": 10, "Performance & Multitasking": 9, "Portability & Build": 7, "Battery Endurance": 7, "Software & Value": 6},
                    },
                    "productivity": {
                        "label": "Laptop Replacement",
                        "weights": {"Performance & Multitasking": 10, "Display & Stylus": 9, "Battery Endurance": 8, "Software & Value": 8, "Portability & Build": 7},
                    },
                },
            },
        )

        t_disp, _ = Criteria.objects.get_or_create(category=tablets, name="Display & Stylus")
        t_pen, _ = Criteria.objects.update_or_create(
            category=tablets, name="Note-Taking Latency", defaults={"parent": t_disp}
        )
        t_perf, _ = Criteria.objects.get_or_create(category=tablets, name="Performance & Multitasking")
        t_bat, _ = Criteria.objects.get_or_create(category=tablets, name="Battery Endurance")
        t_port, _ = Criteria.objects.get_or_create(category=tablets, name="Portability & Build")
        t_val, _ = Criteria.objects.get_or_create(category=tablets, name="Software & Value")
        tablet_criteria_ids = {t_disp.id, t_pen.id, t_perf.id, t_bat.id, t_port.id, t_val.id}

        tablet_catalog = [
            {
                "slug": "apple-ipad-pro-13-m4",
                "brand": "Apple",
                "name": "iPad Pro 13 (M4)",
                "price": "1299.00",
                "description": "Ultra-thin 5.1mm Tandem OLED tablet powered by Apple M4 silicon and Apple Pencil Pro haptics.",
                "specs": {"chip": "Apple M4", "ram_gb": 8, "storage_gb": 256, "screen_in": 13.0, "display_hz": 120, "battery_mah": 10290, "weight_g": 579},
                "pros": "Jaw-dropping Tandem OLED contrast, impossibly thin 5.1mm body, desktop-grade M4 speed.",
                "cons": "iPadOS windowing still limits pro workflows; Pencil Pro and Magic Keyboard cost extra.",
                "scores": [
                    {t_disp: 10, t_pen: 10, t_perf: 10, t_bat: 9, t_port: 9, t_val: 6},
                    {t_disp: 10, t_pen: 10, t_perf: 10, t_bat: 9, t_port: 10, t_val: 7},
                    {t_disp: 10, t_pen: 10, t_perf: 10, t_bat: 8, t_port: 9, t_val: 6},
                    {t_disp: 10, t_pen: 10, t_perf: 10, t_bat: 9, t_port: 9, t_val: 6},
                    {t_disp: 10, t_pen: 10, t_perf: 10, t_bat: 9, t_port: 9, t_val: 6},
                ],
            },
            {
                "slug": "apple-ipad-air-11-m2",
                "brand": "Apple",
                "name": "iPad Air 11 (M2)",
                "price": "599.00",
                "description": "Sweet-spot student and creator iPad featuring M2 silicon, landscape webcam, and Apple Pencil Pro support.",
                "specs": {"chip": "Apple M2", "ram_gb": 8, "storage_gb": 128, "screen_in": 11.0, "display_hz": 60, "battery_mah": 7606, "weight_g": 462},
                "pros": "M2 chip flies through GoodNotes, Procreate, and video edits at half the Pro's price.",
                "cons": "60Hz LCD panel instead of 120Hz ProMotion.",
                "scores": [
                    {t_disp: 8, t_pen: 9, t_perf: 9, t_bat: 8, t_port: 10, t_val: 9},
                    {t_disp: 8, t_pen: 9, t_perf: 9, t_bat: 8, t_port: 9, t_val: 9},
                    {t_disp: 7, t_pen: 9, t_perf: 9, t_bat: 8, t_port: 10, t_val: 9},
                    {t_disp: 8, t_pen: 9, t_perf: 9, t_bat: 9, t_port: 10, t_val: 9},
                    {t_disp: 8, t_pen: 9, t_perf: 9, t_bat: 8, t_port: 9, t_val: 9},
                ],
            },
            {
                "slug": "samsung-galaxy-tab-s9-ultra",
                "brand": "Samsung",
                "name": "Galaxy Tab S9 Ultra",
                "price": "1099.00",
                "description": "Massive 14.6-inch IP68 water-resistant AMOLED canvas with S-Pen included and DeX desktop mode.",
                "specs": {"chip": "Snapdragon 8 Gen 2", "ram_gb": 12, "storage_gb": 256, "screen_in": 14.6, "display_hz": 120, "battery_mah": 11200, "weight_g": 732},
                "pros": "S-Pen included in box, gorgeous 14.6-inch 120Hz AMOLED, true desktop multitasking with DeX.",
                "cons": "732g footprint feels huge for handheld reading on the couch.",
                "scores": [
                    {t_disp: 10, t_pen: 10, t_perf: 9, t_bat: 9, t_port: 6, t_val: 8},
                    {t_disp: 10, t_pen: 10, t_perf: 9, t_bat: 9, t_port: 7, t_val: 8},
                    {t_disp: 10, t_pen: 9, t_perf: 9, t_bat: 9, t_port: 6, t_val: 9},
                    {t_disp: 10, t_pen: 10, t_perf: 9, t_bat: 9, t_port: 6, t_val: 8},
                    {t_disp: 10, t_pen: 10, t_perf: 9, t_bat: 8, t_port: 6, t_val: 8},
                ],
            },
            {
                "slug": "samsung-galaxy-tab-s9-fe",
                "brand": "Samsung",
                "name": "Galaxy Tab S9 FE",
                "price": "449.00",
                "description": "Student-favorite waterproof tablet with S-Pen in the box, 90Hz display, and microSD storage expansion.",
                "specs": {"chip": "Exynos 1380", "ram_gb": 6, "storage_gb": 128, "screen_in": 10.9, "display_hz": 90, "battery_mah": 8000, "weight_g": 523},
                "pros": "Zero-latency S-Pen included out of the box and IP68 durability for USD 449.",
                "cons": "Exynos 1380 is modest for heavy 3D gaming; LCD screen instead of OLED.",
                "scores": [
                    {t_disp: 8, t_pen: 9, t_perf: 7, t_bat: 9, t_port: 9, t_val: 10},
                    {t_disp: 8, t_pen: 9, t_perf: 7, t_bat: 9, t_port: 8, t_val: 9},
                    {t_disp: 8, t_pen: 9, t_perf: 6, t_bat: 9, t_port: 9, t_val: 10},
                    {t_disp: 8, t_pen: 9, t_perf: 7, t_bat: 9, t_port: 9, t_val: 10},
                    {t_disp: 8, t_pen: 9, t_perf: 7, t_bat: 9, t_port: 9, t_val: 9},
                ],
            },
            {
                "slug": "xiaomi-pad-6s-pro",
                "brand": "Xiaomi",
                "name": "Pad 6S Pro 12.4",
                "price": "649.00",
                "description": "High-refresh 144Hz 3K productivity tablet with Snapdragon 8 Gen 2, 10000mAh battery, and 120W HyperCharge.",
                "specs": {"chip": "Snapdragon 8 Gen 2", "ram_gb": 12, "storage_gb": 256, "screen_in": 12.4, "display_hz": 144, "battery_mah": 10000, "weight_g": 590},
                "pros": "120W full charge in 35 minutes, 3:2 aspect ratio ideal for PDFs, flagship performance.",
                "cons": "Focus Pen sold separately; shorter software update cycle than Apple/Samsung.",
                "scores": [
                    {t_disp: 9, t_pen: 8, t_perf: 9, t_bat: 10, t_port: 8, t_val: 9},
                    {t_disp: 9, t_pen: 8, t_perf: 10, t_bat: 10, t_port: 8, t_val: 9},
                    {t_disp: 9, t_pen: 8, t_perf: 9, t_bat: 10, t_port: 8, t_val: 9},
                    {t_disp: 9, t_pen: 9, t_perf: 9, t_bat: 9, t_port: 8, t_val: 9},
                    {t_disp: 9, t_pen: 8, t_perf: 9, t_bat: 10, t_port: 8, t_val: 9},
                ],
            },
            {
                "slug": "huawei-matepad-pro-13",
                "brand": "Huawei",
                "name": "MatePad Pro 13.2",
                "price": "899.00",
                "description": "Featherweight 580g flexible OLED tablet with NearLink M-Pencil (10,000 pressure levels) and 88W charging.",
                "specs": {"chip": "Kirin 9000W", "ram_gb": 12, "storage_gb": 256, "screen_in": 13.2, "display_hz": 144, "battery_mah": 10100, "weight_g": 580},
                "pros": "Ultra-light 13.2-inch OLED with paper-like drawing feel and 144Hz refresh rate.",
                "cons": "No native Google Play Store divides users who rely on Google Workspace.",
                "scores": [
                    {t_disp: 10, t_pen: 10, t_perf: 8, t_bat: 9, t_port: 9, t_val: 5},
                    {t_disp: 10, t_pen: 10, t_perf: 8, t_bat: 9, t_port: 9, t_val: 9},
                    {t_disp: 10, t_pen: 10, t_perf: 7, t_bat: 9, t_port: 9, t_val: 4},
                    {t_disp: 10, t_pen: 10, t_perf: 8, t_bat: 9, t_port: 9, t_val: 8},
                    {t_disp: 10, t_pen: 10, t_perf: 8, t_bat: 9, t_port: 9, t_val: 5},
                ],
            },
            {
                "slug": "lenovo-tab-p12-pro",
                "brand": "Lenovo",
                "name": "Tab P12 Pro",
                "price": "579.00",
                "description": "12.6-inch 120Hz AMOLED entertainment & secondary monitor tablet with quad JBL Dolby Atmos speakers.",
                "specs": {"chip": "Snapdragon 870", "ram_gb": 8, "storage_gb": 256, "screen_in": 12.6, "display_hz": 120, "battery_mah": 10200, "weight_g": 565},
                "pros": "Gorgeous AMOLED screen, doubles as a wireless Windows second monitor, booming JBL audio.",
                "cons": "Older Snapdragon 870 chip and slower Android OS update cadence.",
                "scores": [
                    {t_disp: 9, t_pen: 8, t_perf: 7, t_bat: 9, t_port: 8, t_val: 8},
                    {t_disp: 9, t_pen: 8, t_perf: 7, t_bat: 8, t_port: 8, t_val: 8},
                    {t_disp: 9, t_pen: 7, t_perf: 7, t_bat: 9, t_port: 8, t_val: 8},
                    {t_disp: 9, t_pen: 8, t_perf: 7, t_bat: 9, t_port: 8, t_val: 7},
                    {t_disp: 9, t_pen: 8, t_perf: 7, t_bat: 9, t_port: 8, t_val: 8},
                ],
            },
            {
                "slug": "google-pixel-tablet",
                "brand": "Google",
                "name": "Pixel Tablet",
                "price": "399.00",
                "description": "Clean Android home & media tablet powered by Tensor G2 with optional magnetic Charging Speaker Dock.",
                "specs": {"chip": "Google Tensor G2", "ram_gb": 8, "storage_gb": 128, "screen_in": 11.0, "display_hz": 60, "battery_mah": 7020, "weight_g": 493},
                "pros": "Clean bloat-free Android, smart home hub mode, friendly USD 399 entry price.",
                "cons": "60Hz display and no official first-party keyboard or magnetic stylus.",
                "scores": [
                    {t_disp: 7, t_pen: 6, t_perf: 7, t_bat: 8, t_port: 9, t_val: 8},
                    {t_disp: 7, t_pen: 6, t_perf: 7, t_bat: 8, t_port: 9, t_val: 9},
                    {t_disp: 7, t_pen: 6, t_perf: 7, t_bat: 8, t_port: 9, t_val: 8},
                    {t_disp: 7, t_pen: 5, t_perf: 7, t_bat: 8, t_port: 9, t_val: 8},
                    {t_disp: 7, t_pen: 6, t_perf: 8, t_bat: 8, t_port: 9, t_val: 8},
                ],
            },
        ]

        # Optional --reset: remove obsolete criteria on seeded categories (preserves custom criteria unless --reset is passed)
        if options.get("reset"):
            keep_by_cat = {
                laptops.id: laptop_criteria_ids,
                phones.id: phone_criteria_ids,
                headphones.id: audio_criteria_ids,
                tablets.id: tablet_criteria_ids,
            }
            for cat_id, keep_ids in keep_by_cat.items():
                obsolete = Criteria.objects.filter(category_id=cat_id).exclude(id__in=keep_ids)
                if obsolete.exists():
                    ReviewScore.objects.filter(criteria__in=obsolete).delete()
                    obsolete.delete()

        # Seed all 40 products and 200 buyer reviews
        def seed_product_list(cat_obj: Category, items: list[dict]) -> dict[str, Product]:
            created_map: dict[str, Product] = {}
            for item in items:
                prod, _ = Product.objects.update_or_create(
                    slug=item["slug"],
                    defaults={
                        "category": cat_obj,
                        "brand": item["brand"],
                        "name": item["name"],
                        "price": Decimal(item["price"]),
                        "description": item["description"],
                        "specs": item["specs"],
                    },
                )
                created_map[item["slug"]] = prod
                for idx, score_map in enumerate(item["scores"]):
                    avg_given = round(sum(score_map.values()) / max(len(score_map), 1))
                    overall = max(1, min(10, avg_given))
                    rev, _ = Review.objects.update_or_create(
                        user=reviewers[idx],
                        product=prod,
                        defaults={
                            "overall_rating": overall,
                            "pros": item["pros"] if idx == 0 else "",
                            "cons": item["cons"] if idx in (0, len(item["scores"]) - 1) else "",
                            "comment": f"{REVIEWER_PERSPECTIVES[idx % len(REVIEWER_PERSPECTIVES)]} ({prod.brand} {prod.name})",
                        },
                    )
                    for crit, val in score_map.items():
                        ReviewScore.objects.update_or_create(
                            review=rev, criteria=crit, defaults={"score": val}
                        )
            return created_map

        laptop_map = seed_product_list(laptops, laptop_catalog)
        phone_map = seed_product_list(phones, phone_catalog)
        audio_map = seed_product_list(headphones, audio_catalog)
        tablet_map = seed_product_list(tablets, tablet_catalog)

        SavedProduct.objects.get_or_create(user=admin_user, product=laptop_map["lenovo-loq-15irh8"])
        SavedProduct.objects.get_or_create(user=admin_user, product=laptop_map["asus-rog-zephyrus-g14-2024"])
        SavedProduct.objects.get_or_create(user=admin_user, product=phone_map["galaxy-s24-ultra"])
        SavedProduct.objects.get_or_create(user=admin_user, product=audio_map["sony-wh-1000xm5"])
        SavedProduct.objects.get_or_create(user=admin_user, product=tablet_map["apple-ipad-air-11-m2"])

        # Safe idempotent seed: avoids MultipleObjectsReturned if admin already logged additional decisions
        demo_decision = DecisionEntry.objects.filter(
            user=admin_user,
            category=laptops,
            chosen_product=laptop_map["lenovo-loq-15irh8"],
        ).first()
        if demo_decision is None:
            DecisionEntry.objects.create(
                user=admin_user,
                category=laptops,
                chosen_product=laptop_map["lenovo-loq-15irh8"],
                weights_snapshot={"GPU & AI Performance": 10.0, "Cooling & Thermals": 9.0, "Battery Life": 4.0, "Portability": 5.0},
                rationale="Selected Lenovo LOQ 15IRH8 for CUDA and local LLM workloads.",
                expected_outcome="Smooth local model execution and stable thermals.",
                expected_rating=8,
                actual_experience="Exceeded expectations in PyTorch and Ollama over 6 months.",
                satisfaction_rating=9,
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded 4 categories (40 products across Laptops, Smartphones, Audio & Tablets) and 200 demo reviews."
            )
        )
