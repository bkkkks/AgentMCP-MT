"""
Setup script for MT4 Bot Reverse Engineering System
"""

from setuptools import setup, find_packages

setup(
    name="mt4-reverse-engineer",
    version="1.0.0",
    description="نظام الهندسة العكسية لاستنتاج كود بوتات MT4",
    author="MT4 Reverse Engineer",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "pyautogui>=0.9.54",
        "pillow>=10.0.0",
        "mss>=9.0.0",
        "pywin32>=306",
        "opencv-python>=4.9.0",
        "numpy>=1.26.0",
        "anthropic>=0.18.0",
        "pandas>=2.0.0",
        "pandas-ta>=0.3.14b0",
        "yfinance>=0.2.30",
        "sqlalchemy>=2.0.0",
        "pyyaml>=6.0",
        "python-dotenv>=1.0.0",
        "aiohttp>=3.9.0",
        "rich>=13.0.0",
        "typer>=0.9.0",
        "loguru>=0.7.0",
        "jinja2>=3.1.0",
        "scikit-learn>=1.4.0",
        "tqdm>=4.66.0",
    ],
    entry_points={
        "console_scripts": [
            "mt4-reverse=src.main:app",
        ],
    },
)
