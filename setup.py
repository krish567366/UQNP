"""
Universal Quantum Network Protocols (UQNP)
Setup configuration for PyPI distribution
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="uqnp",
    version="0.1.0",
    author="Krishna Bajpai, Vedanshi Gupta",
    author_email="krishna@krishnabajpai.me, vedanshigupta158@gmail.com",
    description="Universal Quantum Network Protocols - The foundation for global quantum internet",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/uqnp/uqnp-python",
    packages=find_packages(exclude=["tests*", "docs*", "examples*"]),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Science/Research",
        "Intended Audience :: Developers",
        "Topic :: Scientific/Engineering :: Physics",
        "Topic :: System :: Networking",
        "Topic :: Security :: Cryptography",
        "License :: OSI Approved :: Apache Software License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.8",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
            "black>=22.0",
            "flake8>=5.0",
            "mypy>=0.991",
            "pre-commit>=2.20",
        ],
        "docs": [
            "sphinx>=5.0",
            "sphinx-rtd-theme>=1.0",
            "myst-parser>=0.18",
        ],
        "simulation": [
            "matplotlib>=3.5",
            "networkx>=2.8",
            "plotly>=5.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "uqnp-node=uqnp.cli:main",
            "uqnp-sim=uqnp.simulation.cli:main",
        ],
    },
    keywords="quantum, networking, protocols, internet, communication, cryptography, qkd, entanglement",
    project_urls={
        "Bug Reports": "https://github.com/uqnp/uqnp-python/issues",
        "Source": "https://github.com/uqnp/uqnp-python",
        "Documentation": "https://uqnp.readthedocs.io/",
    },
)
