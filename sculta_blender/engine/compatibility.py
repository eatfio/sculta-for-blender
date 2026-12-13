"""Verified API profile for the v0.4.6 Forma-named Sculta release."""

VERSION = "0.4.6"
COMMIT = "48d3a9879a6b3662c47b7647edee0e91d1ef3d6c"
DEFAULT_PORT = 8080
EXPORTS = ("glb", "obj", "stl", "step", "3mf", "svg")
ENGINE_NAMES = ("sculta-server", "forma-server")

RELEASE_ASSETS = {
    "x86_64": "44f50cf72e04ef63150faeb989f119b1d04b74bc9764dc081d1601bd00494123",
    "aarch64": "691a1a3251e46aec3ee2bb58fe477a6b1be8b65847adfa871c2f16cf080ad6ec",
}
