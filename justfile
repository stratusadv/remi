set dotenv-load
set shell := ["sh", "-c"]
set windows-shell := ["powershell.exe", "-c"]

manifest := "src-tauri/Cargo.toml"

webview_software := if os() == "linux" {
    "GDK_BACKEND=x11 WEBKIT_DISABLE_COMPOSITING_MODE=1 WEBKIT_DISABLE_DMABUF_RENDERER=1 " +
    "__EGL_VENDOR_LIBRARY_FILENAMES=/usr/share/glvnd/egl_vendor.d/50_mesa.json " +
    "LIBGL_ALWAYS_SOFTWARE=1"
} else { "" }

[doc('Benchmark the Ask search at a typical, a heavy, and the largest library the app allows')]
[env('TMPDIR', justfile_directory() / 'src-tauri' / 'target')]
bench:
    cargo test --manifest-path {{ manifest }} --config 'profile.dev.opt-level=3' --lib search::benchmark -- --ignored --nocapture

[doc('Benchmark Ask against the live notes service named in .env')]
[unix]
bench-live:
    REMI_MANUAL_NOTES_HOST="$REMI_API_HOST" REMI_MANUAL_NOTES_KEY="$REMI_API_KEY_NOTES" REMI_MANUAL_NOTES_MODEL="${REMI_MANUAL_NOTES_MODEL:-stratus.thinking}" cargo test --manifest-path {{ manifest }} --lib notes::benchmark -- --ignored --nocapture

[doc('Build the installers for the host platform')]
build:
    bun run tauri build

[doc('Check the frontend types and that the backend compiles')]
check:
    bun run typecheck
    cargo check --manifest-path {{ manifest }} --workspace --all-targets

[doc('Run the continuous integration pipeline')]
ci:
    cargo +nightly fmt --manifest-path {{ manifest }} --all --check
    cargo clippy --manifest-path {{ manifest }} --workspace --all-targets -- -D warnings
    cargo test --manifest-path {{ manifest }} --workspace
    bun run typecheck
    bun run lint
    bun run test
    just test-e2e
    just server-lint
    just server-test
    just server-simulation
    just server-system
    just test-world

[doc('Remove the build outputs')]
clean:
    cargo clean --manifest-path {{ manifest }}

[doc('Run the what is new demo in a browser window with its narration')]
[unix]
demo SPEED="normal":
    DEMO_MODE=narrate DEMO_SPEED={{ SPEED }} uv run --only-group demo pytest tests/demo/test_whats_new.py --headed

[doc('Run the email demos, a wrong email fixed and a new computer signed in with an emailed code, in a browser window')]
[unix]
demo-email SPEED="normal":
    DEMO_MODE=narrate DEMO_SPEED={{ SPEED }} uv run --only-group demo pytest tests/demo/test_email.py --headed

[doc('Run the Women in Business journey demo, from the table card to asking the notes, in a browser window')]
[unix]
demo-journey SPEED="normal":
    DEMO_MODE=narrate DEMO_SPEED={{ SPEED }} uv run --only-group demo pytest tests/demo/test_wib_journey.py --headed

[doc('Record the email demos to video.mp4 in .demos/email-change and .demos/email-sign-in with their walkthroughs')]
[unix]
demo-email-video:
    DEMO_MODE=narrate DEMO_VIDEO=1 uv run --only-group demo pytest tests/demo/test_email.py
    uv run --only-group demo limelight-render .demos/email-change --title "Fixing a wrong email in remi"
    uv run --only-group demo limelight-render .demos/email-sign-in --title "Signing in to remi on a new computer"

[doc('Record the Women in Business journey demo to .demos/wib-journey/video.mp4 with its walkthrough')]
[unix]
demo-journey-video:
    DEMO_MODE=narrate DEMO_VIDEO=1 uv run --only-group demo pytest tests/demo/test_wib_journey.py
    uv run --only-group demo limelight-render .demos/wib-journey --title "remi at Women in Business"

[doc('Record the what is new demo to .demos/whats-new/video.mp4 with its walkthrough')]
[unix]
demo-video:
    DEMO_MODE=narrate DEMO_VIDEO=1 uv run --only-group demo pytest tests/demo/test_whats_new.py
    uv run --only-group demo limelight-render .demos/whats-new --title "What is new in remi"

[doc('Build the documentation site and fail on a broken link')]
docs:
    uv run --only-group docs zensical build --strict

[doc('Serve the documentation site with live reload')]
docs-run:
    uv run --only-group docs zensical serve

[doc('Grade Ask answers against the live notes service named in .env')]
[unix]
eval-live:
    REMI_MANUAL_NOTES_HOST="$REMI_API_HOST" REMI_MANUAL_NOTES_KEY="$REMI_API_KEY_NOTES" REMI_MANUAL_NOTES_MODEL="${REMI_MANUAL_NOTES_MODEL:-stratus.thinking}" cargo test --manifest-path {{ manifest }} --lib notes::evaluation::manual_answers -- --ignored --nocapture

[doc('Run ESLint and apply its fixes')]
fix:
    bun run lint:fix

[doc('Format the backend')]
fmt:
    cargo +nightly fmt --manifest-path {{ manifest }} --all

[doc('Regenerate src-tauri/icons and the docs favicon from the source icons, with the small cut at 48 pixels and under and the padded icons for macOS')]
icon:
    bun run tauri icon assets/remi-icon-on-dark.svg
    bun run tauri icon assets/remi-icon-small-on-dark.svg --output target/icon-small
    bun run tauri icon assets/remi-icon-padded-on-dark.svg --output target/icon-padded
    bun run tauri icon assets/remi-icon-padded-small-on-dark.svg --output target/icon-padded-small
    cp target/icon-small/32x32.png src-tauri/icons/32x32.png
    cp target/icon-small/32x32.png docs/assets/remi-icon-32.png
    uv run -q --no-project python design/icon_splice.py .

[doc('Build the Debian package and install it with apt')]
[linux]
install:
    bun run tauri build --bundles deb --no-sign
    sudo apt install --reinstall "./src-tauri/target/release/bundle/deb/remi_$(bun -p "require('./src-tauri/tauri.conf.json').version")_amd64.deb"

[doc('Lint the tree with tigerstyle-lsp, the backend with Clippy, and the frontend with ESLint, and check the backend format')]
lint:
    tigerstyle-lsp check . --format concise
    cargo clippy --manifest-path {{ manifest }} --workspace --all-targets -- -D warnings
    bun run lint
    cargo +nightly fmt --manifest-path {{ manifest }} --all --check

[doc('Lint the backend for Windows with Clippy from any host')]
lint-windows:
    cargo xwin clippy --manifest-path {{ manifest }} --workspace --target x86_64-pc-windows-msvc --all-targets -- -D warnings

[default]
[doc('List every recipe')]
list:
    @just --list

[doc('Register the development build with the desktop so its window shows the remi icon')]
[linux]
register:
    #!/bin/sh
    set -eu
    data="${XDG_DATA_HOME:-$HOME/.local/share}"

    install -D -m 644 src-tauri/icons/32x32.png "$data/icons/hicolor/32x32/apps/remi-development.png"
    install -D -m 644 src-tauri/icons/128x128.png "$data/icons/hicolor/128x128/apps/remi-development.png"
    install -D -m 644 src-tauri/icons/128x128@2x.png "$data/icons/hicolor/256x256/apps/remi-development.png"
    touch "$data/icons/hicolor"

    mkdir -p "$data/applications"
    cat > "$data/applications/remi-development.desktop" <<EOF
    [Desktop Entry]
    Type=Application
    Name=remi
    Exec=sh -c "exec '{{ justfile_directory() }}/src-tauri/target/debug/remi'"
    Icon=remi-development
    NoDisplay=true
    StartupWMClass=remi
    EOF

[doc('Run the app with hot reload')]
[linux]
run: register
    bun run tauri dev

[doc('Run the app with hot reload')]
[macos]
[windows]
run:
    bun run tauri dev

[doc('Run the app with hot reload on the software renderer')]
[linux]
run-software: register
    {{ webview_software }} bun run tauri dev

[doc('Start the PostgreSQL container the server runs and tests against')]
[working-directory('server')]
server-db:
    docker compose up --detach --wait

[doc('Lint the server with Ruff and check its types with ty')]
[working-directory('server')]
server-lint:
    uv run --locked ruff check .
    uv run --locked ty check

[doc('Migrate the local database and run the server on port 8001, beside the docs on 8000')]
[working-directory('server')]
server-run: server-db
    uv run --locked manage.py migrate
    uv run --locked manage.py runserver 127.0.0.1:8001

[doc('Run the server simulations against the local database, each scenario once per seed')]
[working-directory('server')]
server-simulation SEEDS="4" WORKERS="auto": server-db
    SIMULATION_SEED_COUNT={{ SEEDS }} uv run --locked pytest -m simulation -n {{ WORKERS }}

[doc('Install the server dependencies')]
[working-directory('server')]
server-sync:
    uv sync --locked

[doc('Run the server against the stratusadv-portal checkout and the HTTP fakes as live processes')]
[working-directory('server')]
server-system: server-db
    uv run --locked pytest -m system -p no:xdist

[doc('Run the server tests in parallel against the local database')]
[working-directory('server')]
server-test: server-db
    uv run --locked pytest -n auto

[doc('Install the frontend dependencies')]
setup:
    bun install

[doc('Run the Rust tests and the frontend tests')]
test:
    cargo test --manifest-path {{ manifest }} --workspace
    bun run test

[doc('Run the end-to-end tests in Chromium against the mock backend')]
test-e2e:
    bun run test:e2e

[doc('Build the app against a local world, then run the app client, the website, and the real app against the server, the portal, and the fakes')]
[linux]
test-world: server-db
    REMI_ACCOUNT_HOST=http://127.0.0.1:17801 CARGO_TARGET_DIR={{ justfile_directory() }}/src-tauri/target/world bun run tauri build --debug --no-bundle
    cd server && uv run --locked python -m harness.world.run -- cargo test --manifest-path ../src-tauri/Cargo.toml --lib account::live -- --ignored
    cd server && uv run --locked python -m harness.world.run -- bun --cwd={{ justfile_directory() }} run test:world --project website
    cd server && {{ webview_software }} uv run --locked python -m harness.world.run -- xvfb-run -a dbus-run-session --config-file={{ justfile_directory() }}/tests/world/dbus-session.conf -- bun --cwd={{ justfile_directory() }} run test:world --project app

[doc('Count the tokens each Ask question uses against the live notes service named in .env')]
[unix]
tokens-live:
    REMI_MANUAL_NOTES_HOST="$REMI_API_HOST" REMI_MANUAL_NOTES_KEY="$REMI_API_KEY_NOTES" REMI_MANUAL_NOTES_MODEL="${REMI_MANUAL_NOTES_MODEL:-stratus.thinking}" cargo test --manifest-path {{ manifest }} --lib notes::evaluation::manual_tokens -- --ignored --nocapture
