# Installation

Sculta Studio 0.1.0 is a Blender Extension for 5.2 LTS or 5.3. Install `sculta-for-blender-v0.1.0.zip` from **Preferences → Get Extensions → Install from Disk**. Enable **Sculta for Blender** in the add-on preferences, if needed.

## Install the local engine

The extension uses Sculta's `v0.4.6` release at `48d3a9879a6b3662c47b7647edee0e91d1ef3d6c`. Both release binaries are named `forma-server`. The extension also checks for `sculta-server` on PATH and confirms the running version over HTTP.

On Linux x86_64 or aarch64, either download the official release archive and verify its published SHA-256 or run the opt-in installer below from this repository. [Sculta v0.4.6](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.6)

```bash
python scripts/setup_engine.py --directory ./local-engine
```

On Windows or macOS with a supported Blender build, build the release from source if a compatible binary is unavailable. Rust and Cargo are needed only on the machine building the engine.

```bash
git clone https://github.com/wrong-nebula/sculta.git
cd sculta
git checkout --detach 48d3a9879a6b3662c47b7647edee0e91d1ef3d6c
cargo build --locked --release -p forma-server
```

In Blender's add-on preferences, set **Engine executable** to `forma-server` or `forma-server.exe`. To start Blender's managed engine, open the Sculta sidebar and click **Start**. To connect an engine you started yourself, configure the same port and click **Reconnect**. Blender owns the lifecycle only of engines it launches.

```bash
/path/to/forma-server --bind 127.0.0.1:8080
```

Use a free local port when 8080 is already occupied. The Cloud acceptance suite used separately assigned loopback ports because the managed Cloud environment reserves 8080 for its own services.
