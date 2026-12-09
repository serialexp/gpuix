# GPUIX

**React and Solid** for [GPUI](https://github.com/zed-industries/zed/tree/main/crates/gpui), Zed's GPU UI framework.

Write a React or Solid tree in TypeScript. GPUIX paints it with Metal, DirectX, or Vulkan. No Electron. No web view.

`useState` and JSX still apply. Layout, text, and input go through GPUI, not the DOM.

### Runtime paths

- **Bun/Node:** React's reconciler or Solid 2's universal renderer sends atomic
  JSON mutation batches through `@gpuix/native`'s napi bridge. Updates do not
  serialize the entire application tree.
- **Embedded JavaScript:** `gpx` runs the same adapters in QuickJS, with native
  TypeScript/JSX compilation and an in-process `applyBatch` host. This still
  uses JSON mutation batches, but needs no Node/Bun runtime or napi crossing.
- **Embedded Lua/LuaX:** `gpx` provides separate React-like hook and Solid-like
  signal libraries. They use Rust-owned handles and retained-tree updates
  without the JavaScript JSON transport. Lua's signal library is not SolidJS.

All three paths feed Rust's `RetainedTree`, which GPUI uses for layout and
painting. The browser build uses wasm-bindgen instead of napi. See the
[embedded JavaScript](#experimental-embedded-javascript-runtime) and
[LuaX](#experimental-luax-runtime) sections for their current limitations.

### macOS tray / menu-bar icons (`gpx`)

Embedded Lua/LuaX and JavaScript applications own their native trays, using
[gpui-tray](https://github.com/domenkozar/gpui-tray). No launcher flag is needed:
`just start-tray` runs the Lua demo; `just start-tray-js` runs the React demo.
The same JavaScript API works with Solid; it is independent of rendering.
Both recipes build the embedded bundles and enable the launcher's required
`quickjs` feature, including when running the Lua demo.
On macOS, these recipes and `just start` / `just start-solid` launch a development
`.app` under `dist/dev` with a GPUIX Dock icon and application name. Terminal
logging, command-line arguments and watching still work; other platforms run
`gpx` directly. The Dock icon is separate from the application-controlled tray.
Running a bare `gpx` binary directly does not install a Dock icon.

These are **two independent icons**, not one setting mirrored to two places:

| Icon | Configuration | Demo asset |
| --- | --- | --- |
| Dock / Finder / app switcher | `CFBundleIconFile` in the app bundle, set at build time | `scripts/assets/AppIcon.icns` |
| Tray / menu bar | `icon` passed to `create_tray` / `createTray` | `examples/tray/icon.svg` |

The demos currently use matching artwork for convenience. Replacing either
asset does not affect the other. Typically the app icon is full-colour artwork,
while the tray uses a simpler small symbol; tray updates never change the app icon.

```lua
local app = gpuix.create_app()
gpuix.define_window(app, { id = "main", render = function() return gpuix.text("Hello") end })
local tray = gpuix.create_tray(app, {
    icon = "icon.svg",
    tooltip = "My application",
    menu = {
        { label = "Open", onClick = function() gpuix.open_window(app, "main") end },
        { separator = true },
        { label = "Quit", onClick = function() gpuix.quit(app) end },
    },
})
```

```ts
import { createTray, updateTray, removeTray, showWindow, hideWindow, quit }
  from "@gpuix/native/app"

const tray = createTray({
  icon: "icon.svg",
  tooltip: "My application",
  menu: [
    { label: "Open", onClick: showWindow },
    { label: "Hide", onClick: hideWindow },
    { separator: true },
    { label: "Quit", onClick: quit },
  ],
})
```

- `gpuix.create_tray(app, options)` / `createTray(options)` returns an opaque
  application-owned handle. Multiple trays are allowed. Dropping the handle does
  not remove its tray; call `gpuix.remove_tray(tray)` / `removeTray(tray)` explicitly.
- `gpuix.update_tray(tray, options)` / `updateTray(tray, options)` replaces the
  complete icon, tooltip and menu, releasing the old callbacks. Updates to removed
  handles fail; removal is idempotent. Queued clicks for replaced callbacks are ignored.
- Options require `icon` (a PNG or SVG path) and `menu` (an array, possibly empty).
  `tooltip` defaults to an empty string. Relative paths resolve from the entry
  script's directory, not the caller's working directory. Invalid icons fail at
  the script API call, including under `gpx --check`.
- A menu entry is `{ label, onClick, checked?, enabled? }` or
  `{ separator: true }`. Labels must be nonempty, callbacks are required, `checked`
  defaults to false and `enabled` to true. Clicking a checked item does not toggle
  it automatically: update application state and call the update API. Menus are
  flat; submenus are not exposed yet. Open/Quit are application choices, not
  built-in entries. Callbacks run on the script event loop, outside GPUI updates,
  and can update UI state, windows and trays. Native application errors are logged.
- Lua uses existing `open_window` / `close_window` with a named application
  window; `gpuix.quit(app)` quits the whole application. JavaScript's `showWindow()`
  activates or reopens its single window, `hideWindow()` closes it, and `quit()`
  quits the application. `@gpuix/native/app` exports `TrayOptions`, `TrayItem` and
  `TrayHandle` types, does not load the napi addon and currently requires `gpx`;
  calling these APIs under Bun/Node or in a browser throws a descriptive error.

As long as at least one tray exists, closing the last window keeps the script
runtime and its shared state alive. Lua remounts a reopened window's local
component state; JavaScript retains its framework tree and component state.
JavaScript window-key and selection-change subscriptions are restored on reopen.
Removing the last tray restores quit-on-last-window-close, quitting immediately
if no windows remain. Quit removes all icons. A successful full reload replaces
the old runtime's trays; a failed entry reload retains the existing trays. Lua
application reload recreates tray handles and callbacks alongside its definitions.
JavaScript apps with active trays use a full runtime reload (state reset) on
source edits rather than Fast Refresh, so re-evaluating application setup cannot
leave duplicate trays or stale callbacks behind. Apps without trays keep their
existing hot-update behaviour.
Define trays at application scope, not inside rendering functions. An initial
window is still required, and this API is currently macOS-only. Icons retain
their colours; automatic template tinting is not provided.

macOS controls menu-bar placement. On a crowded menu bar, an icon can be hidden
behind the camera notch even when AppKit reports it as visible. Hide some other
menu-bar extras or use a display without a notch to make room; the launcher does
not override system placement.


![A glass dashboard over a painted sky](./docs/images/mail-app.jpg)

Everything above is GPUIX: the glass window, the cards, the schedule,
and native text.

## Quickstart

Create an app from the official example. The command downloads only
`example-app/` and installs its dependencies. There is no repository clone,
native build, or Rust toolchain.

```bash
bunx @gpuix/cli new my-app
cd my-app
bun run dev
```

`@gpuix/react` pulls the native renderer for your platform. Edit `app.tsx` and
the running window remounts on save. Click and keyboard handlers switch to the
new tree without recreating the window.

Using Solid 2 instead? Start with the [Solid quick start](#solid-quick-start).

### Build from scratch

Install the packages directly when you do not want the example app:

```bash
bun add --exact @gpuix/react @gpuix/native react
bun add -d @types/react typescript
```

**Pin your adapter and `@gpuix/native` to the same exact version.** GPUIX is
still pre-1.0, so a new release can break either package. The adapter pulls
`@gpuix/native` with a version range, and that range can install a newer native
binary under an older adapter. Add both as direct dependencies. Upgrade them
together.

### 1. Point TypeScript at the GPUIX JSX types

**`jsxImportSource` is required.** Without it TypeScript uses DOM types, so
`<virtual-list>`, `<markdown>`, `<code>` and `style.hover` all fail to
typecheck.

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "jsxImportSource": "@gpuix/react",
    "strict": true,
    "skipLibCheck": true,
    "noEmit": true
  }
}
```

### 2. Write the entry file

End the file with `render()`. That call creates the window, mounts React, and
starts the frame loop.

```tsx
import { useState } from 'react'
import { render } from '@gpuix/react'

function App() {
  const [count, setCount] = useState(0)
  return (
    <div style={{ padding: 24, backgroundColor: '#1a1a1a', height: '100%' }}>
      <div
        onClick={() => setCount((c) => c + 1)}
        style={{
          padding: 12,
          borderRadius: 8,
          cursor: 'pointer',
          backgroundColor: '#232323',
          hover: { backgroundColor: '#2c2c2c' },
        }}
      >
        <text style={{ color: '#e2e2e2' }}>Count: {count}</text>
      </div>
    </div>
  )
}

render(<App />, { title: 'My App', width: 800, height: 600 })
```

> [!IMPORTANT]
> **Give every `<text>` a `color`.** GPUI does not inherit `color` from a
> parent, so text with no color paints **black** and disappears on a dark
> surface.

### 3. Run it

```bash
bun --hot app.tsx
```

For hot reload during development, use `bun --hot` rather than plain `bun`.
A save then remounts React on the same window instead of opening a second one.

Bun is not required to run the renderer. GPUIX uses Node-API native bindings,
and React apps also run on Node.js, as [`disktree`](./disktree/) does. For
Node.js, compile TSX to JavaScript first or use a Node-compatible TSX loader.
The `--hot` option and same-window hot-remount workflow described below are
Bun-specific; running an app on Node.js does not provide Bun's hot reload.

### 4. Ship a binary

```bash
bun build --compile app.tsx --outfile dist/app
./dist/app
```

The binary carries the renderer, so it runs with no Bun and no Node install.

For a smaller ship set, run the same React app on
[hermes-node](./website/src/guides/hermes.mdx) instead of Bun. That path is
**12 MB** plus a **22 MB** native sidecar. The steps are in that guide.

### 5. Wrap it in an app with an icon

A raw Mach-O has no Dock icon. Use
[cargo-packager](https://github.com/crabnebula-dev/cargo-packager) to wrap the
binary. Config: [Config](https://docs.rs/cargo-packager/latest/cargo_packager/config/struct.Config.html).
CLI: [docs.rs/cargo-packager](https://docs.rs/cargo-packager/latest/cargo_packager/).

```bash
cargo install cargo-packager --locked
```

Build an `.icns` from a 1024 PNG, then pack. Pass the `.icns`, not a 1024 PNG.
cargo-packager rejected a 1024 PNG with `No matching IconType`.

```bash
mkdir AppIcon.iconset
sips -z 16 16 icon-1024.png --out AppIcon.iconset/icon_16x16.png
sips -z 32 32 icon-1024.png --out AppIcon.iconset/icon_16x16@2x.png
sips -z 32 32 icon-1024.png --out AppIcon.iconset/icon_32x32.png
sips -z 64 64 icon-1024.png --out AppIcon.iconset/icon_32x32@2x.png
sips -z 128 128 icon-1024.png --out AppIcon.iconset/icon_128x128.png
sips -z 256 256 icon-1024.png --out AppIcon.iconset/icon_128x128@2x.png
sips -z 256 256 icon-1024.png --out AppIcon.iconset/icon_256x256.png
sips -z 512 512 icon-1024.png --out AppIcon.iconset/icon_256x256@2x.png
sips -z 512 512 icon-1024.png --out AppIcon.iconset/icon_512x512.png
sips -z 1024 1024 icon-1024.png --out AppIcon.iconset/icon_512x512@2x.png
iconutil -c icns AppIcon.iconset -o AppIcon.icns
```

**Bun** (one binary):

```json
{
  "productName": "My App",
  "version": "0.1.0",
  "identifier": "dev.example.app",
  "binariesDir": "dist",
  "outDir": "bundle",
  "binaries": [{ "path": "app", "main": true }],
  "icons": ["AppIcon.icns"],
  "formats": ["app"]
}
```

```bash
cargo packager --release --config packager.json
open "bundle/My App.app"
```

**Hermes** needs the `.node` next to the exe. List it as a **second binary**,
not a resource. Resources go in `Contents/Resources`. `dlopen` looks in
`Contents/MacOS`.

```json
{
  "binaries": [
    { "path": "gpuix-hermes", "main": true },
    { "path": "gpuix-native.darwin-arm64.node", "main": false }
  ]
}
```

`formats` is the host OS only:

| OS | `formats` | Output |
|---|---|---|
| macOS | `"app"`, then `"dmg"` | `.app`, optional `.dmg` |
| Windows | `"nsis"` | setup `.exe` |
| Linux | `"appimage"` | `.AppImage` |

On this machine the Bun chat `.app` is **82 MB**. The Hermes counter `.app`
is **34 MB**.

### 6. Auto-update

Packaging does **not** turn on updates. The running app calls
`checkUpdate` on `@gpuix/native`. HTTP uses the same `reqwest_client` as
`<img>`. There is no second native addon.

Host on **GitHub Releases**. Create the release first. CI packs on each OS,
signs, and uploads the bundle plus its `.sig`. The app hits
`https://github.com/OWNER/REPO/releases/latest`. That rewrites to
`https://api.github.com/repos/OWNER/REPO/releases/latest`. The updater
reads `tag_name` and `assets`, then GETs the sibling `{name}.sig`.

Sign once:

```bash
cargo packager signer generate
```

Store the private key and its password as repo secrets
`CARGO_PACKAGER_SIGN_PRIVATE_KEY` and
`CARGO_PACKAGER_SIGN_PRIVATE_KEY_PASSWORD`. Put the **public** key in the app.

```tsx
import { checkUpdate } from '@gpuix/native'
import { render } from '@gpuix/react'
import { App } from './app'

async function maybeUpdate() {
  const update = await checkUpdate('0.1.0', {
    endpoints: ['https://github.com/OWNER/REPO/releases/latest'],
    pubkey: '<public key from signer generate>',
  })
  if (update) await update.downloadAndInstall()
}

maybeUpdate()
render(<App />)
```

`https://github.com/OWNER/REPO` is the same endpoint.

Packager only builds the **host** OS. Run it on macOS, Linux, and Windows.
`--release` is the packager profile (look in `binariesDir` for a release
binary). It is not `cargo build --release`. Signing is automatic when those
two env vars are set. Source:
[cargo-packager CLI](https://docs.rs/cargo-packager/latest/cargo_packager/).

With `productName: "My App"`, `version: "0.1.0"`, and
`binaries: [{ "path": "app", "main": true }]`, packager writes:

| OS | `formats` | Files in `outDir` (`bundle/`) |
|---|---|---|
| macOS | `"app"` | `My App.app`, then on sign `My App.app.tar.gz` + `My App.app.tar.gz.sig` |
| Linux | `"appimage"` | `app_0.1.0_x86_64.AppImage` + `.sig` |
| Windows | `"nsis"` | `app_0.1.0_x64-setup.exe` + `.sig` |

The macOS updater wants the **`.app.tar.gz`**, not the `.app` and not a
`.dmg`. Packager tars the `.app` only when it signs. Linux and Windows names
use the **binary stem** (`app`), not `productName`. NSIS arch is `x64`, not
`x86_64`. A missing sibling `.sig` is an error.

Create the GitHub release yourself, then pack and upload. `--clobber`
replaces an asset if CI retries. Do **not** upload a feed JSON.

```bash
# macOS
bun build --compile app.tsx --outfile dist/app
cargo packager --release --config packager.json
gh release upload v0.1.0 \
  "bundle/My App.app.tar.gz" \
  "bundle/My App.app.tar.gz.sig" \
  --clobber

# Linux
bun build --compile app.tsx --outfile dist/app
cargo packager --release --config packager.json
gh release upload v0.1.0 \
  bundle/app_0.1.0_x86_64.AppImage \
  bundle/app_0.1.0_x86_64.AppImage.sig \
  --clobber

# Windows
bun build --compile app.tsx --outfile dist/app.exe
cargo packager --release --config packager.json
gh release upload v0.1.0 \
  bundle/app_0.1.0_x64-setup.exe \
  bundle/app_0.1.0_x64-setup.exe.sig \
  --clobber
```

`downloadAndInstall()` replaces the packaged files. It does **not** relaunch.
Quit after it returns, or the next start uses the new app.

HTTPS is in the native crate. This works on **Bun** and **hermes-node**. It
does not exist in the browser wasm build. The repo must be **public**, or
GitHub will 404 the API. Optional: put a Cloudflare cache in front of
`api.github.com`. Same GitHub JSON. Not a custom schema.

### Start from the example app

[`example-app/`](https://github.com/remorses/gpuix/tree/main/example-app) is a complete todo app in one file, with `dev`,
`build`, `web:dev` and `typecheck` scripts already wired. Create a copy with
`bunx @gpuix/cli new my-app`.

![The GPUIX todo example app](./docs/images/todo-app.png)

### Shell completions

Install completions for the `gpuix` command:

```bash
bun add -g @gpuix/cli
gpuix completions install
```

## Examples

| Example | Run | What it shows |
|---|---|---|
| **todo** | `bun run dev` in [`example-app/`](https://github.com/remorses/gpuix/tree/main/example-app) | The starting point: one file, a `<virtual-list>`, a native `<input>`, and an animated sidebar |
| **blurred window** | `bun run blurred-window` | A macOS frosted-glass surface using GPUI's native vibrancy backdrop and transparent titlebar |
| **chat** | `bun --hot chat.tsx` | A GPUIX app: transparent titlebar, animated sidebar, per-thread transcripts, demo replies, composer, `<markdown>` |
| **timeline** | `bun --hot timeline.tsx` | A video-editor timeline: clip dragging, edge trimming with snapping, playhead scrubbing, marquee selection, zoom under the pointer, and a two-axis pan with a frozen ruler and track column |
| **mail** | `bun --hot mail.tsx` | A Superhuman-style mail client: three panes, thread list, and a Framer newsletter |
| **disktree** | `npx disktree [dir]`, source in [`disktree/`](https://github.com/remorses/gpuix/tree/main/disktree) | A port of [tobi/disktree](https://github.com/tobi/disktree) published to npm: scans a folder or the whole disk on worker threads, draws a translucent treemap on a frosted window, and ranks what could go |
| **native-text** | `bun --hot native-text.tsx` | The three native text components with a tab switcher |
| **counter** | `bun --hot counter.tsx` | The smallest possible app: state, events, hover |
| **diff** | `bun --hot diff.tsx` | A diff viewer composed from `<div>` and `<text>` in JS, for comparison |
| **web** | `bun run web` from the repository root | The ChatGPT example rendered in a browser canvas with WebGPU |

The todo app lives in [`example-app/`](https://github.com/remorses/gpuix/tree/main/example-app) and is meant to be copied with `bunx @gpuix/cli new`.
The rest live in [`examples/`](https://github.com/remorses/gpuix/tree/main/examples). Those `bun --hot` commands need a clone of this repo and a local native build. They will not run against the published packages alone.

Or download a standalone **chat** build from the [GitHub release](https://github.com/remorses/gpuix/releases). No Bun or Rust install is required.

```bash
tar -xzf example-chat-aarch64-apple-darwin.tar.gz
./example-chat-aarch64-apple-darwin
```

The archive keeps the executable bit, so there is no `chmod` step. macOS may still block the unsigned binary the first time. Right-click the file, choose **Open**, and confirm.

On Windows, download `example-chat-x86_64-pc-windows-msvc.exe` for x64 or
`example-chat-aarch64-pc-windows-msvc.exe` for ARM64 and double-click it. On Linux,
the file is `example-chat-x86_64-unknown-linux-gnu.tar.gz`.

The chat and disktree desktop examples keep the native Windows title bar for
dragging, minimizing, maximizing, and closing the window. Other platforms keep
their existing custom chrome.

disktree reveals the selection in Finder on macOS or Explorer on Windows.
On Linux it opens the selected folder, or a file's parent folder, with
`xdg-open`. A file-manager launch failure appears in the selection panel
without stopping the app.

The web example bundles the same React app and reconciler as the desktop chat
example. wasm-bindgen exposes mutations and event callbacks to the existing
retained tree and `GpuixView`, which run through GPUI's browser platform.

The web build needs nightly Rust and the matching wasm-bindgen CLI:

```bash
rustup toolchain install nightly --component rust-src --target wasm32-unknown-unknown
cargo install wasm-bindgen-cli --version 0.2.127 --locked
bun run web
```

The generated Wasm uses shared memory, so the page must be cross-origin
isolated. Production servers must send these headers on the **top-level
document**:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

`require-corp` then constrains **cross-origin** subresources, which must supply
their own CORS or `Cross-Origin-Resource-Policy`. Serve the JavaScript and the
Wasm from the same origin as the document and nothing else is needed.

`bun run web` rebuilds the Wasm only when `packages/native/wasm` is missing.
After a Rust change, force it:

```bash
bun scripts/web.ts --rebuild
```

#### Hot reload in the browser

`bun run web` serves the example through Bun's frontend dev server, so an edit
to `examples/chat.tsx` arrives as a **React Fast Refresh** update. Components
swap in place and `useState` survives, which means the composer text, the
sidebar selection, and the scroll position all stay where they were. The GPUI
canvas is never re-created and the ~19 MB Wasm module is never re-fetched.

Fast Refresh only applies to a module whose exports are all components. Edit
anything else, such as the entry file, and Bun reloads the page instead. Both
paths are correct; the reload is only slower.

The Wasm half is a **singleton and must never re-evaluate**.
`WebGpuixRenderer::init` fails with `GPUIX web is already running` once its
thread-local app exists, and GPUI's browser platform appends its own canvas to
`<body>`. What protects it is not that it lives in `node_modules`; Bun bundles
it into the same client registry as your app. It is that Bun re-runs only the
**changed** module and then walks upward through its importers, so an unchanged
dependency stays evaluated and cached. Two rules follow:

- do not call `import.meta.hot.accept("./your-app", ...)` in the entry file.
  Bun runs an importer's dependency-accept callback **even when the imported
  module already self-accepted**, so that callback would remount the tree on top
  of a successful refresh and throw away every `useState`
- keep the `@gpuix/native` import in a module that can never become a Refresh
  boundary and is never explicitly accepted

The chat example puts a virtualized `<diff>` and a GFM table inside an assistant
turn, inside a scrolling transcript:

![A diff and a markdown table inside a chat turn](./docs/images/chat-diff.png)

Markdown, code and a virtualized diff in one frame:

![Markdown, code and diff rendered together](./docs/images/showcase.png)

## Architecture

GPUIX bridges React and Solid to GPUI using a **shared mutation-based runtime**.
Desktop apps use napi-rs; browser apps load the same Rust renderer through
wasm-bindgen. Each framework adapter collects changed elements into one atomic
mutation batch. Rust applies that batch to a retained element tree that GPUI
reads each frame.

```
┌─────────────────────────────────────────────────────────────────┐
│  React or Solid (JavaScript)                                    │
│                                                                 │
│  function App() {                                               │
│    const [count, setCount] = useState(0)                        │
│    return (                                                     │
│      <div style={{ display: 'flex', gap: 8 }}>                  │
│        <div onClick={() => setCount(c => c + 1)}>               │
│          Count: {count}                                         │
│        </div>                                                   │
│      </div>                                                     │
│    )                                                            │
│  }                                                              │
└─────────────────────────────────────────────────────────────────┘
                    │ napi desktop / wasm-bindgen browser
                    │ applyBatch([
                    │   ["createElement", 1, "div"],
                    │   ["setStyle", 1, {...}],
                    │   ["setRoot", 1]
                    │ ])
                    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Rust host bridge                                               │
│                                                                 │
│  RetainedTree ── stores elements, styles, event flags           │
│       │                                                         │
│       ▼  each GPUI frame                                        │
│  GpuixView::render() → build_element() → GPUI elements          │
└─────────────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────────────┐
│  GPUI                                                           │
│                                                                 │
│  Metal, DirectX, Vulkan, or browser WebGPU / WebGL2             │
│  Flexbox layout via Taffy                                       │
└─────────────────────────────────────────────────────────────────┘
```

## Why This Works

GPUI is an **immediate-mode** UI framework — it rebuilds the entire element tree every frame. Instead of fighting this, GPUIX embraces it:

1. The React or Solid adapter detects a state change and queues host mutations (`createElement`, `setStyle`, `appendChild`, etc.)
2. `applyBatch()` validates and applies the complete commit to the Rust **RetainedTree**
3. On each GPUI frame, `GpuixView::render()` walks the RetainedTree and calls `build_element()` to produce ephemeral GPUI elements
4. GPUI lays them out (Taffy flexbox) and renders to the GPU
5. Only **changed elements** cross the FFI boundary. The framework adapter sends minimal mutations

React and Solid use the same IDs, mutation queue, event routing, testing API,
automation client, observers, and text-search matcher. Their framework-specific
schedulers and component contexts stay in the adapter packages.

## Mutation API

The mutation surface between JS and Rust is one atomic method. Desktop uses napi and the browser uses wasm-bindgen:

```ts
type MutationHost = Pick<GpuixRenderer, "applyBatch">
```

`createMutationQueue` only needs that. Window size, focus, and selection use smaller host types (`WindowSizeHost`, `SelectionHost`). `NativeRenderer` is `MutationHost` plus those methods, so a fake can implement `applyBatch` alone.

Element IDs are plain numbers generated by an incrementing counter in JS. React may abandon work in concurrent render mode, so GPUIX keeps new host nodes in JS until React places the accepted subtree during commit. Only then are its mutations added to the batch. `applyBatch()` applies that accepted commit atomically and marks the Rust view dirty for the next frame.

## Event Flow

Events travel from GPUI back to React through a `ThreadsafeFunction` on desktop
and a wasm-bindgen callback in the browser.

```
User clicks element id=3
       │
       ▼
GPUI fires on_click on the element
       │
       ▼
Rust closure calls emit_event_full(callback, 3, "click", {x, y, ...})
       │
       ▼
Desktop ThreadsafeFunction / browser callback sends EventPayload
       │
       ▼
JS event registry: eventHandlers.get(3)?.get("click")?.(payload)
       │
       ▼
React handler runs: onClick={() => setCount(c => c + 1)}
       │
       ▼
State update triggers re-render → reconciler sends mutations back to Rust
```

Event handlers are stored in a JS-side registry keyed by `(elementId, eventType)`. Rust only knows **whether** an element has a listener (via `setEventListener`), not the closure itself — the actual handler lives in JS.

## Packages

- **`@gpuix/native`**: Rust bindings plus the framework-neutral TypeScript host runtime. It owns host types, mutation batching, renderer state, event routing, observers, native testing, and automation.
- **`@gpuix/native/host`**: host contracts, mutation helpers, renderer ownership, window observers, selection observation, and text search. Importing it does not load the `.node` addon.
- **`@gpuix/native/testing`**: the shared `TestRenderer` over the real `TestGpuixRenderer`.
- **`@gpuix/native/automation`**: the shared automation protocol, client, locators, and process launcher.
- **`@gpuix/react`**: the React reconciler and React components. It preserves its existing exports and re-exports shared testing, automation, search, and observer APIs.
- **`@gpuix/solid`**: the Solid 2 universal renderer, Solid primitives, motion, Select, Combobox, Tooltip, Bun preload, and build plugin.
- **`@gpuix/cli`** — `gpuix new` downloads `example-app/`, sets its published React dependency, and installs it as a standalone project.

Pin the selected adapter and `@gpuix/native` to the **same exact version**.
GPUIX is still pre-1.0. Breaking changes can land before v1. Upgrade them
together.

### Solid quick start

Install Solid and the official Solid adapter:

```bash
bun add --exact @gpuix/solid @gpuix/native solid-js@2.0.0-rc.15
```

Use Solid's preserved JSX. The preload compiles application `.tsx` and `.jsx`
files with Solid's compiler (`@solidjs/compiler`) for its universal renderer,
and selects Solid's client runtime: the development build, with Solid's
checks and warnings, unless `NODE_ENV` is `production`.

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "preserve",
    "jsxImportSource": "@gpuix/solid",
    "strict": true,
    "skipLibCheck": true,
    "noEmit": true
  }
}
```

```toml
preload = ["@gpuix/solid/preload"]
```

```tsx
import { createSignal } from 'solid-js'
import { render } from '@gpuix/solid'

function App() {
  const [count, setCount] = createSignal(0)
  return (
    <div style={{ padding: 24, backgroundColor: '#1a1a1a', height: '100%' }}>
      <div onClick={() => setCount((value) => value + 1)}>
        <text style={{ color: '#e2e2e2' }}>Count: {count()}</text>
      </div>
    </div>
  )
}

render(() => <App />, { title: 'Solid GPUIX', width: 800, height: 600 })
```

Run it directly. No wrapper command or Vite configuration is required.

```bash
bun app.tsx
bun --hot app.tsx
```

For production `Bun.build`, pass the exported plugin, and run the build with
`NODE_ENV=production` for Solid's production build:

```ts
import solidPlugin from '@gpuix/solid/bun-plugin'

await Bun.build({
  entrypoints: ['./app.tsx'],
  target: 'bun',
  outdir: './dist',
  plugins: [solidPlugin],
})
```

`@gpuix/solid` targets Solid 2.0, pinned to `2.0.0-rc.15` until 2.0 is
released. Solid 2.0 changes how updates apply: a signal write shows up in
reads and in the window after Solid's next microtask flush, not right away.
Event handlers flush before they return; in tests, call `flushSync` on the
test root. The [Solid 2.0 migration guide](https://github.com/solidjs/solid/blob/solid-js%402.0.0-rc.15/documentation/solid-2.0/MIGRATION.md)
covers the rest (`omit`/`merge`, split effects, `onSettled`, contexts as
providers).

The full Solid adapter API is in the [Solid guide](./website/src/guides/solid.mdx).

## Building

This section is for **working on GPUIX itself**. To build an app with it, see
[Quickstart](#quickstart) instead. Installing the packages needs no Rust
toolchain and no submodule.

### Prerequisites

1. Rust toolchain
2. Node.js 18+
3. Xcode with Metal Toolchain (macOS)

The `cli/` and `disktree/` builds use Node.js to set executable permissions on
Unix. Windows needs no `chmod` command.

```bash
# Install Metal Toolchain if needed
xcodebuild -downloadComponent MetalToolchain

# Install dependencies
bun install

# Check out the pinned GPUI fork
git submodule update --init --recursive

# Build native package
cd packages/native
bun run build

# Build React package
cd ../react
bun run build

# Build Solid package
cd ../solid
bun run build

# Run example (use tmux for long-running sessions)
cd ../../examples
bun --hot counter.tsx
```

### Linux source builds and tests

Install Bun, Node.js (including npm), the pinned Rust toolchain, and the
GPUI system dependencies. On Debian/Ubuntu:

```bash
sudo apt-get install gcc g++ clang libfontconfig-dev libwayland-dev \
  libxkbcommon-x11-dev libx11-xcb-dev libssl-dev libzstd-dev \
  libvulkan1 mesa-vulkan-drivers vulkan-validationlayers
bun install --frozen-lockfile
bun run build
```

The default native build includes the headless WGPU test renderer. React,
Solid, Lua, and screenshot tests need no X11/Wayland session, but do need a
Vulkan driver (Mesa software rendering also works). Run `bun run test` in
`packages/react`, `packages/solid`, `packages/native`, `examples`, and
`example-app`. Native package tests additionally require the generated browser
assets: install `wasm-bindgen-cli` version `0.2.127`, the nightly Rust toolchain
with `rust-src` and `wasm32-unknown-unknown`, then run `bun run build:web` in
`packages/native`.

To include embedded JavaScript parity tests, run `bun run build:quickjs` in
`packages/native` before rerunning the React and Solid suites. Embedded apps
continue processing events and hot reloads on Linux without a tray backend;
native tray APIs remain macOS-only. A live desktop app still requires an
X11/Wayland session, unlike the headless component tests.

Linux/FreeBSD headless tests control file pickers explicitly. Call
`const pending = renderer.promptForPaths(options)`, then
`renderer.respondToPathPrompt(["/path/to/file"])` and await `pending`. Pass
`null` to simulate cancellation. Answering when no prompt is pending throws;
this simulation API is unavailable with the macOS/Windows visual test host.

### Windows ARM64 source builds

**Windows builds cover x64 and ARM64.** CI builds ARM64 on GitHub's
`windows-11-arm` runner, tests the native addon with ARM64 Node.js and Bun,
and includes it in the native npm packages and standalone chat release assets.
Use an ARM64 runtime to load the ARM64 addon; the loader selects the package
from the runtime's architecture, not the machine's architecture.

In Visual Studio Installer, install **Desktop development with C++**, the
ARM64 MSVC tools, a Windows SDK, C++ Clang tools, and CMake. Open a developer
PowerShell with those tools available. [ring requires Clang for Windows ARM64](https://github.com/briansmith/ring/blob/main/BUILDING.md).

If `clang` is not on `PATH`, add Visual Studio's ARM64 LLVM directory:

```powershell
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vs = & $vswhere -latest -products '*' -property installationPath
$llvm = Join-Path $vs 'VC\Tools\Llvm\ARM64\bin'
if (!(Test-Path "$llvm\clang.exe")) { throw 'Install the ARM64 Clang tools in Visual Studio Installer' }
$env:PATH = "$llvm;$env:PATH"

node -p 'process.arch' # must print arm64
bun -p 'process.arch'  # must print arm64
clang --version
cmake --version

rustup target add aarch64-pc-windows-msvc
$env:CARGO_BUILD_TARGET = 'aarch64-pc-windows-msvc'
bun install
Push-Location packages/native
bun run build
Pop-Location
Push-Location packages/react
bun run build
Pop-Location
Push-Location packages/solid
bun run build
Pop-Location
```

Run these commands from a repository checkout with the pinned `zed/` submodule
already initialized, as in the build steps above. Matching runtime and addon
architectures is required; renaming an x64 binary does not make it ARM64.

## Usage

```tsx
import React, { useState } from 'react'
import { render } from '@gpuix/react'

function App() {
  const [count, setCount] = useState(0)
  return (
    <div style={{ display: 'flex', gap: 8, padding: 16 }}>
      <div
        style={{ backgroundColor: '#3b82f6', borderRadius: 8, padding: 12, cursor: 'pointer' }}
        onClick={() => setCount(c => c + 1)}
      >
        <div style={{ color: '#ffffff' }}>Count: {count}</div>
      </div>
    </div>
  )
}

render(<App />, {
  title: 'My App',
  width: 800,
  height: 600,
  titlebarTransparent: true,
  windowBackground: 'blurred',
  trafficLightX: 16,
  trafficLightY: 17,
})
```

`render()` creates the native window, mounts React, and starts the frame loop.
The red traffic-light button quits the process. Start the app again from the
terminal.

| Option | Values | Purpose |
|---|---|---|
| `titlebarTransparent` | boolean | Hide the native titlebar so the app draws chrome under the traffic lights |
| `windowBackground` | `"opaque"` (default), `"transparent"`, `"blurred"` | Window fill. `"blurred"` is the macOS vibrancy backdrop |
| `trafficLightX` / `trafficLightY` | pixels | Traffic-light origin. The chat example uses `(16, 17)` |
| `transparent` | boolean | Same as `windowBackground: "transparent"` when that option is unset |
| `appName` | string | Name inside the macOS `Hide X` and `Quit X` items. Defaults to `title` |
| `focus` | boolean, default `true` | `false` opens the window behind the active app, like `open -g` |
| `show` | boolean, default `true` | `false` opens the window hidden. Call `activateWindow()` to reveal it |

Call it again after a save and it remounts the tree on the same window.

### The macOS menu bar

GPUIX installs the application menu bar for you, so a fresh app already answers
`⌘Q`, `⌘H`, `⌥⌘H`, `⌘M`, and `⌘W`. Without it `NSApp.mainMenu` is nil, macOS
paints an empty menu bar, and those shortcuts do not exist at all: AppKit only
provides them through menu items.

```
Apple    <executable>             Window
         ├ Services               ├ (AppKit window tiling)
         ├ Hide <appName>   ⌘H    ├ Minimize          ⌘M
         ├ Hide Others     ⌥⌘H    ├ Zoom
         ├ Show All               ├ Close Window      ⌘W
         └ Quit <appName>   ⌘Q    └ (open windows)
```

**`appName` does not set the title of the application menu.** macOS takes that
from the executable, so `bun app.tsx` shows `bun` during development and a
`bun build --compile` binary shows its own file name. Only a real `.app` bundle
changes it. `appName` reaches the items inside the menu, and nothing else.

There is **no Edit menu**, on purpose. A menu key equivalent is consumed by
AppKit before the window sees the key event, so an Edit menu carrying `⌘C`
would take the keystroke away from text selection and from `<input>`.

Use **`render()`**, not `createRenderer()`, in the app entry. `bun --hot`
re-runs the whole file on save. `createRenderer()` plus `init()` would then
build a second host. `render()` is idempotent: the first call owns the window,
later calls only remount React.

`createRenderer()`, `createRoot()`, and `startFrameLoop()` stay public for
tests and custom hosts. Pass `{ renderer }` into `render()` when you already
have one.

**One renderer drives one root.** A renderer owns one window, one native root
id, and one event map, so `createRoot()` throws if that renderer already has a
mounted root. Call `unmount()` on the first root before you create another;
`render()` already does that for you.

### Background launch

For embedded Lua/LuaX and QuickJS apps, use `gpx --background` to override
window creation with `focus: false`, without editing the application:

```bash
gpx --background --dev-server 0 examples/solid-workspace/main.luax
```

The dev server still requires `GPUIX_DEV_TOKEN`. This is a non-activating
launch, not headless rendering: windows still exist, and screenshots and
synthetic automation input remain available. Lua window definitions also use
this policy when opened later. Explicit application requests to activate or
focus a window can still bring it forward. Platform support is the same as
`focus: false` below; Linux currently ignores that option.

`focus: false` opens the window **without taking focus**. The app you were
typing in keeps the caret and the active titlebar. `show: false` goes further
and opens no window at all, so the process runs with a live React tree and
nothing on screen.

```tsx
render(<App />, { title: 'Notes', focus: false })
```

**Turn this on whenever a coding agent runs your app.** An agent that starts
the app to check its work will otherwise yank the window in front of whatever
you are doing, mid-sentence, once per iteration. With `focus: false` the agent
still gets a real GPU-rendered window it can screenshot and click, and you keep
your editor. See [Let an agent drive the app](#let-an-agent-drive-the-app).

`activateWindow()` brings the window forward and focuses it. It is the only way
to reveal a `show: false` window. Reach it from any component with
`useGpuixRequired()`:

```tsx
import { useGpuixRequired } from '@gpuix/react'

function Reveal() {
  const renderer = useGpuixRequired()
  return <div onClick={() => renderer.activateWindow?.()}>Show</div>
}
```

Outside React, call it on the renderer that `createRenderer()` returned.

### Window controls

The desktop renderer exposes GPUI's native minimize, zoom, and fullscreen
operations. Reach them through `useGpuixRequired()` or the renderer returned by
`createRenderer()`.

```tsx
function WindowControls() {
  const renderer = useGpuixRequired()
  return (
    <div style={{ display: 'flex', gap: 8 }}>
      <div onClick={() => renderer.minimizeWindow?.()}>Minimize</div>
      <div onClick={() => renderer.zoomWindow?.()}>Zoom</div>
      <div onClick={() => renderer.toggleFullscreen?.()}>Fullscreen</div>
    </div>
  )
}
```

`minimizeWindow()`, `zoomWindow()`, and `toggleFullscreen()` work on macOS,
Windows, Linux, and FreeBSD. `zoomWindow()` uses the platform's native zoom or
maximize operation. These methods are not available in the browser renderer.

### File picker

`promptForPaths()` opens the operating system's file picker. It resolves with
the selected absolute paths, or `null` when the user cancels.

```tsx
import { useGpuixRequired } from '@gpuix/react'

function AttachFiles() {
  const renderer = useGpuixRequired()

  const attach = async () => {
    const paths = await renderer.promptForPaths?.({
      files: true,
      multiple: true,
      prompt: 'Attach',
    })
    if (paths) console.log(paths)
  }

  return <div onClick={attach}>Attach files</div>
}
```

With no options, the picker selects one file. Set `directories: true` to select
directories instead. macOS can select files and directories in one prompt;
Windows and Linux require one kind per prompt. Invalid options and platform
picker failures reject. The browser method rejects because browsers return
`File` objects, not operating-system paths. An injected custom renderer can
omit this optional capability.

On the current Windows GPUI backend, the system dialog does not distinguish
cancellation from other `IFileDialog::Show` errors, so both resolve with
`null`. This needs a fix in GPUI before GPUIX can report those errors.

| Platform | `focus: false` | `show: false` |
|---|---|---|
| macOS | window orders in front without becoming key, like `open -g` | honored |
| Windows | `SW_SHOWNOACTIVATE` | honored |
| Linux | **ignored**, the window opens focused | **ignored** |

The process still gets a **Dock icon** on macOS. GPUI sets the regular
activation policy, so there is no menu-bar-agent mode yet. For a real
background daemon, run the app from a `launchd` agent in
`~/Library/LaunchAgents/`; launchd never activates the process.

### Custom fonts

`registerFont()` makes a font that is not installed on the machine available to
`fontFamily`. It takes the bytes of a **TrueType or OpenType** file (`.ttf` or
`.otf`).

```tsx
import { readFileSync } from 'node:fs'
import { useGpuixRequired } from '@gpuix/react'

function LoadFonts() {
  const renderer = useGpuixRequired()
  useEffect(() => {
    renderer.registerFont?.(readFileSync('./Inter-Regular.ttf'))
  }, [renderer])
  return <div style={{ fontFamily: 'Inter' }}>Hello</div>
}
```

Text that already named the family repaints with the font once it is
registered, so there is no need to register before the first render. Register
every weight and style of a family you use; text picks the closest one.

The font must have family, full and PostScript names and a glyph for `"m"`.
GPUI aborts the process on a font without the names, and silently drops a font
without the glyph, so `registerFont()` throws for both and for bytes that are
not a font. Fonts load into the process and last until it exits.

WOFF and WOFF2 are not supported; convert them to TrueType first. The browser
renderer does not have this method, use `FontFace` there.

### Let an agent drive the app

Make focus opt-in through the environment, so a human run behaves normally and
an agent run stays out of the way:

```tsx
render(<App />, {
  title: 'Notes',
  focus: process.env.GPUIX_BACKGROUND !== '1',
})
```

```bash
bun app.tsx                      # you: window comes to the front
GPUIX_BACKGROUND=1 bun app.tsx   # agent: window opens behind your editor
```

`launch()` passes `env` straight through, so an agent script sets it once and
every screenshot, click, and assertion runs on a window that never interrupts
you:

```ts
import { launch } from '@gpuix/react/automation'

const app = await launch({
  command: 'bun',
  args: ['app.tsx'],
  env: { GPUIX_BACKGROUND: '1' },
})

await app.getByTestId('bump').waitFor()
await app.getByTestId('bump').click()
await app.screenshot({ path: 'tmp/after-click.png' })
await app.close()
```

Focus is the only thing that changes. **Automation does not need focus.**
`click()` hits the last painted bounds and `screenshot()` reads the GPU
surface, so both work while the window sits behind your editor, and even on a
`show: false` window that is not on screen at all.

```
  agent ──►  launch({ env: { GPUIX_BACKGROUND: '1' } })
                │
                ▼
           GPU window renders and paints without activation
                │
                ├──►  getByTestId(..).click()   ✓  hits the last painted bounds
                ├──►  screenshot({ path })      ✓  reads the GPU surface
                ├──►  fill() / press()          ✓  uses the live input pipeline
                └──►  close()

  you   ──►  keep typing, your editor stays frontmost the whole time
```

`fill()` and `press()` use the live GPUI window input pipeline. They work
without activating the desktop window. **Linux ignores `focus`**, so an agent
there still gets a focused window.

Prefer `createTestRoot()` when you can. It opens **no window at all**, so
nothing can steal focus and keyboard input works. Reach for `launch()` plus
`focus: false` when the check needs a real window, real GPU paint, or a real
process.

### flushSync

The root is a **concurrent root**, so React commits in a later microtask.
`flushSync` forces the render and the commit to finish before it returns, the
same as in `react-dom`.

```tsx
import { flushSync } from '@gpuix/react'

flushSync(() => setSidebarOpen(true))
```

It flushes **React only**, down to one `applyBatch` call. After it returns the
native retained tree is up to date, including styles and text.

It does **not** wait for GPUI. Layout and paint still happen on the next frame,
exactly like the browser paints after a DOM mutation. To see pixels, wait a
frame in the app, or call `renderer.flush()` in a test.

Use it when an ordering bug depends on the commit landing first: an unmount
before a remount, or a state change before you feed the next event.

## Debug frame overlay

GPUI paints frame-time stats into the window after layout. The overlay is not
a React element. A React FPS label would update every frame and cause more work.

```tsx
render(<App />, { title: 'My App', debugFrameOverlay: 'full' })
```

| Mode | What you see |
|---|---|
| `hidden` | nothing (default) |
| `minimal` | last draw time, e.g. `8.3 MS` |
| `full` | `CUR`, `1%`, `10%`, `MAX`, `FRAMES` |

Or call the renderer:

```ts
renderer.setDebugFrameOverlay('full')
renderer.cycleDebugFrameOverlay()
renderer.resetDebugFrameOverlayStats()
renderer.getDebugFrameOverlay() // 'hidden' | 'minimal' | 'full'
renderer.getDebugFrameOverlayStats()
// { currentMs, p90Ms, p99Ms, maxMs, frames, samples }
```

`p90Ms` is the overlay **10%** line. `p99Ms` is the **1%** line. Those are the slow tail.

The overlay shows **draw time**, not FPS. `8.3 MS` is about 120 Hz.

The chat example has a regression test for this: `examples/chat.perf.test.tsx`. It times mount, wheel draw, and sidebar clicks. It asserts p95, not every frame.

The default example suite excludes this hardware-timing test so shared CI runner variance does not fail functional checks. Run it explicitly on the target Mac:

On macOS, `THROTTLE=utility` restarts the process under `taskpolicy -c utility`. That pins work to E-cores. It is an **M1/M2 Air CPU** proxy, not Chrome 6x. GPU and RAM stay fast. `THROTTLE=background` is slower.

```bash
cd examples
THROTTLE=utility bun run test:perf
THROTTLE=utility bun --hot chat.tsx
```

## Hot reload

### 1. End the file with `render()`

```tsx
import { render } from '@gpuix/react'

function App() {
  return <div style={{ padding: 16 }}>hello</div>
}

render(<App />, { title: 'My App', width: 800, height: 600 })
```

Do **not** call `createRenderer()` or `init()` in this file. `bun --hot` re-runs
the whole entry on save. A second `init()` would open a second window.

### 2. Start the app with `bun --hot`

Prefer **`bun --hot`** over a plain `bun` or `tsx` run. Without `--hot`, a
save starts a second process. With it, `render()` remounts React on the same
window.

```bash
bun --hot app.tsx
```

### 3. Save the file

```
save .tsx  ►  bun re-evaluates the entry  ►  render() remounts React
                     │
                     ▼
              GpuixRenderer, window, GPU stay
```

The first `render()` creates the native host and stores it on `globalThis`.
Each save unmounts the React tree and mounts a new one on that same host.

**Stays:** window, GPU device, native `.node` addon, GPUI scroll physics.

**Resets:** `useState`, focus, React event handlers.

This is a remount, not React Refresh. Keeping hook state needs Bun to inject
`$RefreshReg$` during `--hot`. That transform exists on
`bun build --react-fast-refresh` only. Tracked in
[oven-sh/bun#40179](https://github.com/oven-sh/bun/issues/40179).

Native `.node` edits still need a rebuild. See [Developing the Rust side](#developing-the-rust-side).

On **macOS**, `startFrameLoop` calls `renderer.tick()` at a fixed rate (~125fps by
default). Each tick drains only ready AppKit events and Core Foundation sources,
then returns without waiting for the next native wake. Bun timers, sockets, promises,
and PTY callbacks can run between ticks. Pass `{ frameMs }` to change the rate, and
call `.stop()` on the returned handle to end it.

A **runtime throw does not freeze the window.** The frame loop catches errors from
`tick()`, native event callbacks catch throws from React handlers, and `render()`
installs `uncaughtException` / `unhandledRejection` listeners so bun stays alive.
The window shows the stack and a **Reload** button that remounts the last
`render()` tree. Save under `bun --hot` also remounts. The process does not
exit.

On **Windows and Linux**, GPUI runs its normal blocking native event loop on one
dedicated Rust UI thread. `tick()` does not pump that loop. It only reports
whether the UI thread is still inside `Platform::run`. `startFrameLoop` still
creates a JavaScript timer so last-window-close can return false and `render()`
can `process.exit`, matching macOS. All platforms use GPUI's native platform,
window, renderer, input, scroll, clipboard, keyboard, and IME implementations.
The embedded macOS run-loop extension comes from the pinned GPUIX fork. CI runs
the full React and example test suites through DirectX on Windows.

> [!IMPORTANT]
> On macOS, never drive `tick()` from a `setImmediate` loop. That spins at tens of thousands of
> ticks per second and burns **73% CPU on a completely idle app**, versus **1%** when
> paced.

## Native animations

Use **`motion.div`** to animate from an initial style to a target style. React
sends the target once. Rust calculates intermediate values and requests GPUI
frames until the transition finishes, without a React render or N-API call for
each frame.

### Animate a target

```tsx
import { motion } from '@gpuix/react'

function WelcomeCard() {
  return (
    <motion.div
      initial={{ width: 0, opacity: 0 }}
      animate={{ width: 320, opacity: 1 }}
      transition={{ duration: 0.25, ease: 'easeOut' }}
      style={{ overflow: 'hidden' }}
    >
      <text style={{ color: '#ffffff' }}>Welcome</text>
    </motion.div>
  )
}
```

Set **`initial={false}`** when the element must mount at its first `animate`
target. Later `animate` changes still transition normally. If a target changes
while motion is active, the next transition starts from the current visible
value, so reversing an animation does not jump.

### Targets and timing

Motion currently accepts these **numeric targets**:

| Target | Range or unit |
|---|---|
| `width`, `height` | pixels, zero or greater |
| `top`, `right`, `bottom`, `left` | pixels |
| `opacity` | `0` through `1` |
| `borderRadius` | pixels, zero or greater |

The **transition** uses seconds, like Motion for React:

| Option | Default | Values |
|---|---:|---|
| `duration` | `0.3` | Non-negative seconds |
| `delay` | `0` | Non-negative seconds |
| `ease` | `"easeOut"` | `"linear"`, `"ease"`, `"easeIn"`, `"easeOut"`, `"easeInOut"`, or `[x1, y1, x2, y2]` |

Springs, keyframes, variants, and shared layout animations are not available
yet. **Exit** uses `AnimatePresence`, like Motion for React.

### Animate a sidebar

Animate an **outer clipping container** and keep the inner sidebar at a fixed
width. This reveals or hides the content without reflowing its text on every
frame.

```tsx
import { motion } from '@gpuix/react'
import type { ReactNode } from 'react'

function SidebarFrame({
  collapsed,
  children,
}: {
  collapsed: boolean
  children: ReactNode
}) {
  const sidebarWidth = 252
  const dividerWidth = 1

  return (
    <motion.div
      initial={false}
      animate={{ width: collapsed ? 0 : sidebarWidth + dividerWidth }}
      transition={{ duration: 0.2, ease: 'easeOut' }}
      style={{
        display: 'flex',
        flexDirection: 'row',
        height: '100%',
        flexShrink: 0,
        overflow: 'hidden',
      }}
    >
      <div style={{ width: sidebarWidth, height: '100%', flexShrink: 0 }}>
        {children}
      </div>
      <div style={{ width: dividerWidth, height: '100%', flexShrink: 0 }} />
    </motion.div>
  )
}
```

The **chat example** uses this pattern. The sidebar remains mounted while its
outer width moves between `253` and `0` pixels.

### Animate unmount

A `motion.div` with **`exit`** only leaves after that target finishes, and only
when it is a child of **`AnimatePresence`**. Without `AnimatePresence`, React
destroys the node on the same commit.

```tsx
import { AnimatePresence, motion } from '@gpuix/react'

function Toast({ show }: { show: boolean }) {
  return (
    <AnimatePresence>
      {show ? (
        <motion.div
          key="toast"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
        >
          <text>Saved</text>
        </motion.div>
      ) : null}
    </AnimatePresence>
  )
}
```

Give every child a **unique `key`** when more than one child can leave. Set
**`initial={false}`** on `AnimatePresence` to skip enter on the first paint.
A child with no `exit` is removed without a tween. Exit still completes when
the target already matches, when the node is outside a virtual list's painted
window, or when invalid runtime data makes the native target unusable.

`AnimatePresence` also accepts **`onExitComplete`**, which runs after every
leaving child is gone. `useIsPresent()` reports whether a custom descendant is
leaving. `usePresence()` returns the same status plus `safeToRemove`, for a
custom exit that decides when the retained child can unmount.

```tsx
import { usePresence } from '@gpuix/react'

function DeferredRemoval() {
  const [isPresent, safeToRemove] = usePresence()

  return (
    <div onClick={() => !isPresent && safeToRemove?.()}>
      <text>{isPresent ? 'Ready' : 'Click to remove'}</text>
    </div>
  )
}
```

`motion.div` accepts **`onMotionComplete`**. It runs when the current native
target settles. If React changes the target before an older completion reaches
JavaScript, the stale completion is ignored.

### Capture exact frames

The [automation API](#automation) can freeze the native motion clock and render
specific timestamps. This avoids timer sleeps and gives CI the same frames on
every run.

```tsx
import { connectTest } from '@gpuix/react/automation'
import { createTestRoot } from '@gpuix/react/testing'
import { ChatApp } from './chat'

const { render, renderer } = createTestRoot()
render(<ChatApp />)
const app = await connectTest(renderer)

const startedAt = await app.clock.pause()
await app.getByTestId('sidebar-collapse').click()

await app.captureFrames('review/sidebar', [
  startedAt,
  startedAt + 50,
  startedAt + 100,
  startedAt + 150,
  startedAt + 200,
])

await app.clock.resume()
```

## Scrolling

Containers with `overflow: "scroll"` become natively scrollable. GPUI handles scroll physics, clipping, and offset persistence automatically.

Plain scroll containers still build every child. Use `<virtual-list>` below when the collection can grow large.

> [!IMPORTANT]
> **Nested scrolling is not supported.** One parent may scroll. An inner
> `overflow: "scroll"`, `<virtual-list>`, or `<diff>` must not. GPUI gives both
> hitboxes the same wheel event, so the inner list steals the gesture.
>
> Keep long inner content in that parent. Collapse it behind an **expandable**
> (preview plus Show more) instead of giving the child its own viewport.
>
> Horizontal overflow is the exception. `overflowX: "scroll"` on a wide child
> (a code row, a table) does not steal the vertical wheel. GPUIX lays that
> scroller out as a flex viewport with `minWidth: 0`. The wide child must not
> shrink: set `flexShrink: 0` or a definite width. Swipe on **X** to pan.
> A vertical wheel stays on the parent.

```tsx
function Expandable({
  preview,
  children,
}: {
  preview: React.ReactNode
  children: React.ReactNode
}) {
  const [open, setOpen] = useState(false)
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {open ? children : preview}
      {!open && <div onClick={() => setOpen(true)}>Show more</div>}
    </div>
  )
}
```

```tsx
function ScrollableList() {
  return (
    <div style={{ height: 300, overflow: 'scroll' }}>
      {items.map((item, i) => (
        <div key={i} style={{ height: 60, padding: 12 }}>
          {item.name}
        </div>
      ))}
    </div>
  )
}
```

Per-axis scrolling: use `overflowX: "scroll"` or `overflowY: "scroll"`.
`overflow: "scroll"` scrolls both axes at once from a single diagonal gesture,
like a browser.

A flex column stretches its children to the cross axis, so a two-axis container
needs its rows to state a width. Without one there is nothing to pan on **X**:

```tsx
<div style={{ width: 260, height: 220, overflow: 'scroll', display: 'flex', flexDirection: 'column' }}>
  {rows.map((row) => (
    <div key={row.id} style={{ display: 'flex', width: 810, flexShrink: 0 }}>
      {row.cells}
    </div>
  ))}
</div>
```

### Panes that must move together

A native scroll container cannot drive a **frozen header**. GPUI moves the
container on the wheel frame, and the JavaScript callback that would move the
header arrives a frame later, so the header tears away during a fast pan.

When two panes must stay locked to the pixel, own the offset in React: put one
`onScroll` listener on a non-scrolling parent, keep `scrollX` and `scrollY` in
state, and translate each pane's content with an absolutely positioned wrapper.
Zed does the same; the editor owns its scroll position and paints the gutter and
the text from it.

```tsx
function Pane({ offsetX, children }: { offsetX: number; children: React.ReactNode }) {
  return (
    <div style={{ flexGrow: 1, minWidth: 0, overflow: 'hidden', position: 'relative' }}>
      {/* An empty positioned box still takes hits, so opt it out. */}
      <div style={{ position: 'absolute', left: -offsetX, top: 0, pointerEvents: 'none' }}>
        {children}
      </div>
    </div>
  )
}
```

Keep the moving subtree in a `memo` component whose props do not change during a
pan. The wheel then costs a handful of style mutations, not one per row. The
[timeline example](./examples/timeline.tsx) does this for a ruler, a track
column, and a clip grid.

For programmatic scroll, use a host ref. `scrollIntoView()` walks to the nearest
scroll parent. `scrollTo` and `scrollToItem` still exist on the renderer when
you already have an id.

```tsx
function ProgrammaticScroll() {
  const lastItem = useRef<PublicInstance>(null)

  return (
    <>
      <div style={{ height: 200, overflow: 'scroll' }}>
        {items.map((item, i) => (
          <div key={i} ref={i === items.length - 1 ? lastItem : undefined}>
            {item}
          </div>
        ))}
      </div>
      <div onClick={() => lastItem.current?.scrollIntoView?.()}>Jump to last</div>
    </>
  )
}

renderer.scrollTo(elementId, x, y)        // set offset directly
renderer.scrollToItem(elementId, index)   // scroll child into view
renderer.scrollIntoView(elementId)        // nearest scroll parent
renderer.getScrollOffset(elementId)       // returns [x, y] or null
```

## Virtual lists

Use `<virtual-list>` for **long, variable-height collections** such as message lists. React and Rust retain every row, but GPUI only builds, lays out, and paints rows near the viewport.

```tsx
function MessageList({ messages }: { messages: Message[] }) {
  return (
    <virtual-list
      alignment="bottom"
      followTail
      estimatedItemHeight={180}
      style={{ flexGrow: 1, minHeight: 0 }}
    >
      {messages.map((message) => (
        <Message key={message.id} message={message} />
      ))}
    </virtual-list>
  )
}
```

The list needs a **bounded height** or bounded flex space. Its direct children are rows and can contain any GPUIX host or custom element.

| Prop | Default | Purpose |
|---|---:|---|
| `alignment` | `"top"` | Use `"bottom"` for chat-style initial positioning |
| `followTail` | `false` | Follow appended rows until the user scrolls away |
| `overdraw` | `512` | Extra pixels built outside the viewport |
| `estimatedItemHeight` | none | Height hint for unmeasured rows. **Required** with `itemCount` |

### How virtualization works

**React reconciliation stays normal.** The complete keyed child list crosses the mutation protocol and remains in Rust's retained tree. GPUIX defers only the expensive GPUI element construction, layout, and paint work.

```text
React Fiber + Rust RetainedTree    all row IDs, props, text, and events
                 │
                 ▼
          GPUI ListState          row count and measured height cache
                 │
                 ▼ visible indexes plus overdraw
          cx.processor            re-enters GpuixView after root render
                 │
                 ▼
          fresh BuildCtx          builds only the requested React subtree
                 │
                 ▼
       GPUI layout and paint      visible rows only
```

### Row heights

**Rows do not need equal heights, and you do not need to know them.** GPUI measures a row when it enters the viewport. `estimatedItemHeight` is a **hint for rows nothing has measured yet**, not a size contract.

```text
index:     0        1        2        3        4        5        6        7
       ┌────────┬────────┬────────┬────────┬────────┬────────┬────────┬────────┐
       │  hint  │  hint  │measured│measured│measured│  hint  │  hint  │  hint  │
       │  220px │  220px │  184px │  512px │   96px │  220px │  220px │  220px │
       └────────┴────────┴────────┴────────┴────────┴────────┴────────┴────────┘
           ▲                          ▲                          ▲
           │                          │                          │
     estimate only         real, variable heights          estimate only
                          (viewport plus overdraw)
```

The sum of that height cache is the scroll length, so a rough estimate only affects **scrollbar accuracy** before a row is visited. The measured height replaces the estimate automatically, and the scrollbar converges as you scroll.

When a retained descendant changes, GPUIX marks its direct row for remeasurement, so a streaming row grows correctly. Appending, removing, or reordering keyed rows keeps measurements for rows whose IDs did not change.

`estimatedItemHeight` is optional in children mode, where every row exists and can be measured. It is **required** with `itemCount`, because React never mounts the rows outside the window and native has no element to measure. Those indexes render as an empty box of the estimated height until React mounts the real row.

### Row boundaries

Each **direct host child** is one virtual row. Give every row a stable React key and one host root:

```tsx
<virtual-list style={{ height: 500 }}>
  {messages.map((message) => (
    <div key={message.id} style={{ paddingBottom: 24 }}>
      <Message message={message} />
    </div>
  ))}
</virtual-list>
```

A row can contain nested `<div>`, `<text>`, `<markdown>`, `<code>`, `<diff>`, `<input>`, and `<textarea>` elements. Focusable rows stay active when they move offscreen, so keyboard input and native editor state are preserved. Those children must not scroll. Nested scrolling is not supported; see [Scrolling](#scrolling).

### Chat tail behavior

Combine `alignment="bottom"` and `followTail` for a chat thread:

```tsx
<virtual-list
  alignment="bottom"
  followTail
  estimatedItemHeight={220}
  style={{ flexGrow: 1, minHeight: 0 }}
>
  {turns.map((turn) => (
    <ChatTurn key={turn.id} turn={turn} />
  ))}
</virtual-list>
```

The list follows new rows while the user is at the bottom. Scrolling upward pauses tail following. Returning to the bottom enables it again. A streaming final row is remeasured as its content grows.

### Scroll anchoring

The list is anchored on a **row index**, not on a pixel offset. In children mode React reconciles by key, so that index still lands on the same row after a prepend: the rows already on screen stay exactly where they are. A browser does the same, and calls it scroll anchoring.

One exception, also copied from the browser: a top-aligned list that is scrolled to the **very top** stays at the top, so a prepended row is visible.

```text
scrolled down                          pinned to the top
┌──────────────────┐                   ┌──────────────────┐
│ new row  (above) │  ◄── inserted     │ new row          │  ◄── inserted, visible
├──────────────────┤                   ├──────────────────┤
│ ░░ viewport ░░░░ │  stays put        │ ░░ viewport ░░░░ │  follows the insert
│ ░░░░░░░░░░░░░░░░ │                   │ ░░░░░░░░░░░░░░░░ │
└──────────────────┘                   └──────────────────┘
```

That is what a todo list or a feed wants: `setItems((current) => [fresh, ...current])` puts the new row on screen. A history pane that loads older pages while the user reads should use `alignment="bottom"` instead, so a page load never moves the text.

**With `itemCount`, the app owns the correction.** There is no key to reconcile against, so the index is all there is. Prepending shifts every row down one slot, and the anchor keeps pointing at the old number, so the content slides by exactly the number of rows you inserted. Move `windowStart` by the same amount:

```tsx
const prepend = (fresh: Row) => {
  setRows((current) => [fresh, ...current])
  // The anchor is an index. One new row above the window means every existing
  // row moved down one, so the window has to move with it.
  setWindowStart((start) => (start === 0 ? 0 : start + 1))
}
```

Leave `windowStart` at `0` alone; the list is pinned to the top there and the new row should be visible.

### Programmatic scrolling

Use a ref to call the same renderer scroll methods as a plain scroll container:

```tsx
function Results({ rows }: { rows: Result[] }) {
  const renderer = useGpuixRequired()
  const listRef = useRef<{ id: number } | null>(null)

  const reveal = (index: number) => {
    if (listRef.current) {
      renderer.scrollToItem?.(listRef.current.id, index)
    }
  }

  return (
    <>
      <virtual-list ref={listRef} style={{ height: 400 }}>
        {rows.map((row) => (
          <ResultRow key={row.id} row={row} />
        ))}
      </virtual-list>
      <div onClick={() => reveal(rows.length - 1)}>Reveal latest</div>
    </>
  )
}
```

`scrollTo`, `scrollToItem`, and `getScrollOffset` all support virtual lists.

On a virtual list, `scrollToItem` takes an optional **pixel offset** and the
list reports its logical anchor:

```tsx
renderer.scrollToItem(listId, index, offsetInItem)  // offset in px, may be negative
renderer.getListScrollTop(listId)  // [itemIndex, offsetInItemPx, viewportHeightPx] or null
```

A **negative offset anchors the viewport top above the row**, and the next
layout resolves it against real measured heights. That is the tool for
infinite-scroll history: while the reader waits in a loading row, read
`getListScrollTop`, commit the fetched page, then re-anchor on the message
that was under the loading row with a negative offset. The message stays at
the same pixel while the new rows are measured above it —
`examples/infinite-chat.tsx` is the worked example.

An `itemIndex` equal to the item count is gpui's **at-end sentinel**: a
bottom-aligned list resting at its very end. A reader waiting at a trailing
loading row usually sits there, and the viewport height in the same tuple is
what converts that into a position relative to the trailing rows
(`EDGE_HEIGHT - viewportHeight` in the example).

Virtual-list `scrollToItem` calls are applied on the **next render, after
that frame's child splice**, so an index computed against a just-committed
child list is never shifted twice.

### Performance model

| Work | Plain scroll container | `<virtual-list>` children | `<virtual-list>` + `itemCount` |
|---|---|---|---|
| React Fiber nodes | All rows | All rows | Visible window |
| Rust retained nodes | All rows | All rows | Visible window |
| GPUI row construction | All rows | Visible rows plus overdraw | Visible rows plus overdraw |
| Layout and paint | All rows | Visible rows plus overdraw | Visible rows plus overdraw |
| Height metadata | None | One lightweight entry per row | One lightweight entry per logical row |

The children form still creates every React child, so a 10,000-row `turns.map` is slow to mount. Pass `itemCount` and `windowStart` and render only that slice to mount a window too. Collections with millions of rows still need application-level paging or a data-owning native element.

React releases temporary child-placement lists after a subtree mounts. A
5,000-turn chat retained 45.6 MiB of JS heap instead of 47.7 MiB; windowed
lists avoid those host nodes altogether.

Native host elements keep their event and custom-prop maps only when needed.
On a 75,000-element chat, the retained Rust tree used 33.6 MB instead of
44.5 MB. This changes memory use, not the event or prop API.

### Keep scroll fast

A wheel event notifies the window view. GPUI then rebuilds the **visible**
rows and Taffy lays them out again. Draw time is the cost of those rows, not
the length of the list.

Put a long list on `<virtual-list>`. Keep `overdraw` near one extra
viewport. Put fat content in one native node (`<markdown>`, `<code>`, `<diff>`),
not a tree of React spans.

The host `<virtual-list>` still retains every React child. Pass `itemCount`,
`estimatedItemHeight` and `windowStart`, then render only that window, so mount
does not create every row. Native ignores `itemCount` when the estimate is
missing, so a jump cannot collapse unmounted rows to height 0.

There is **no `VirtualList` wrapper component**. The window is app state:
only the app knows when it must widen, for example when a filter grows
`itemCount` without any scroll. Keep `start` in `useState`, move it from
`onVisibleRange`, and slice around it.

```tsx
const WINDOW = 40

const Transcript = memo(function Transcript({ turns }: { turns: Turn[] }) {
  const [start, setStart] = useState(0)
  const end = Math.min(turns.length, start + WINDOW)
  return (
    <virtual-list
      itemCount={turns.length}
      windowStart={start}
      estimatedItemHeight={220}
      style={{ flexGrow: 1, minHeight: 0 }}
      onVisibleRange={(event) =>
        setStart(Math.max(0, Math.floor(event.startIndex ?? 0) - WINDOW / 4))
      }
    >
      {turns.slice(start, end).map((turn) => (
        <ChatTurn key={turn.id} turn={turn} />
      ))}
    </virtual-list>
  )
})

function ChatApp() {
  const [collapsed, setCollapsed] = useState(false)
  const [turns, setTurns] = useState(initialTurns)
  return (
    <div style={{ display: 'flex', flexDirection: 'row', height: '100%' }}>
      <Sidebar collapsed={collapsed} onCollapse={() => setCollapsed(true)} />
      <Transcript turns={turns} />
      <Composer onSend={(text) => setTurns((current) => [...current, { text }])} />
    </div>
  )
}
```

`turns` is a new array only when a message arrives. Sidebar and draft updates
leave that reference alone, so `memo` skips the map. The chat example uses
this pattern.

`overflowX: "scroll"` on a wide child must not steal the vertical wheel.
GPUIX sets `restrict_scroll_to_axis` on that path. Native
`overflow_x_scroll()` must call the same method.

Turn on `debugFrameOverlay: 'full'` while you scroll. The overlay is **draw
time**. `8.3 MS` is about 120 Hz.

### Pannable surfaces must cull

`<virtual-list>` is the only thing that virtualizes. A surface where **you** own
the offset — a timeline, a node graph, a map — places its children absolutely,
so GPUI builds and lays out **every** retained child on every frame. Nothing
skips them for you.

`memo` and culling fix different halves, and only one of them is the draw:

```
memo(Layer)  ►  cuts React work and the applyBatch mutations
cull in JS   ►  cuts GPUI build, Taffy layout, and paint
```

You already know the offset, so the visible window is a `useMemo` away:

```tsx
const visible = useMemo(() => {
  const from = scrollX / pxPerSecond
  const to = (scrollX + viewportWidth) / pxPerSecond
  return clips.filter((clip) => clip.start <= to && clip.start + clip.duration >= from)
}, [clips, scrollX, pxPerSecond, viewportWidth])
```

The timeline example measures both, on 3,259 clips across 26 tracks:

| Wheel pan, one full frame | p50 |
|---|---|
| Culled | **7.7 ms** |
| `memo` only, no culling | **92 ms** |

> [!IMPORTANT]
> A perf sample must include `renderer.flush()`. Without it you time the React
> update and none of the GPUI build, layout, and paint that follows. The
> `memo`-only number above looks like **0.6 ms** if you forget.

## Text input

`<input>` and `<textarea>` use GPUI's platform input handler. They support a
native caret, text selection, IME composition, clipboard actions, undo/redo,
grapheme-safe deletion and mouse positioning.

```tsx
<textarea
  value={draft}
  placeholder="Ask anything"
  minRows={1}
  maxRows={8}
  onChange={(event) => setDraft(event.value ?? '')}
/>

<textarea
  value={draft}
  onChange={(event) => setDraft(event.value ?? '')}
  onSubmit={send}
/>
```

`Enter` inserts a newline in a `<textarea>`. Pass **`onSubmit`** to emit that
event on Enter instead; `Shift+Enter` still inserts a newline. An `<input>`
always emits `onSubmit` on Enter. The editor updates natively first, then
reports the complete value to React.
`value` changes can replace the native content, but keeping the same prop value
does not reject an edit like a browser-controlled input.

The focused caret stays solid during edits and then blinks every 500ms while
idle. It stops scheduling repaint frames on blur or while the window is
inactive. Override its colour through the shared native theme:

```tsx
<input theme={{ caret: '#22c55e' }} />
```

When the clipboard has no text, `Cmd+V` or `Ctrl+V` continues to `onKeyDown`
instead of disappearing inside the editor. Applications can then handle an
image-only or file-only clipboard themselves. Copied files also propagate even
when the operating system includes their paths as fallback text. Mixed text and
image clipboard content still pastes its text.

**`fontSize` and `lineHeight`** in `style` size each row. Without `lineHeight`,
the row uses GPUI's default leading, so a larger `fontSize` grows the box.
Pass `lineHeight` to set the row in pixels. `minRows` and `maxRows` multiply
that height. An explicit `height` still overrides both.

```tsx
<textarea
  value={draft}
  minRows={1}
  maxRows={8}
  style={{ fontSize: 14, lineHeight: 20 }}
  onChange={(event) => setDraft(event.value ?? '')}
/>
```

### Scrollbars

A container with `overflow: 'scroll'` scrolls but draws no scrollbar. Give it a
`scrollbarColor` and gpuix paints a thumb over its content, on each axis that has
more to show:

```tsx
<div style={{ height: 300, overflow: 'scroll', scrollbarColor: '#8884', scrollbarWidth: 6 }}>
  {rows}
</div>
```

`scrollbarWidth` is the thickness in px and defaults to 6. The thumb is as long
as the viewport is of the content (never under 20px), fully rounded, and sits
on the right edge, or the bottom for sideways scrolling, leaving the corner free
when both show. It is painted from the scroll offset in the frame the content
moves, so a wheel tick costs nothing beyond that frame. It is a drawing, not a
control: it takes no pointer input, so it cannot be dragged. It applies to
`overflow: 'scroll'` containers and to `<virtual-list>`. A list's thumb comes
from the heights the list has measured (and `estimatedItemHeight` for rows it has
not reached), the same totals it scrolls by, so it only runs along the right edge
and its length settles as rows are measured. `padding` on a `<virtual-list>` insets
its rows on all four sides, and the thumb stays at the list's own edge, past the
padding, where a browser puts a padded scroller's scrollbar.

### Give memory back when idle

A JavaScript engine collects on allocation pressure, so after a burst of work
(the first mount, opening a large screen) the heap stays at its peak until the
next burst. `collectGarbageWhenIdle()` runs one full collection once the app has
stopped committing for a while, then waits for the next burst.

```tsx
import { collectGarbageWhenIdle } from '@gpuix/react'

const stop = collectGarbageWhenIdle() // checks every 5s, collects after two quiet checks
```

It uses `Bun.gc(true)`, or `gc()` where Node runs with `--expose-gc`, and does
nothing in a runtime that has neither. Quiet means no mutation batch reached a
renderer and the process is under half a core. The batch count decides, not CPU
alone, because a focused text field blinks its caret in native code and redraws
twice a second. Pass `activity`, `collect`, `checkMs`, `quietChecks` or
`busyCpu` to change what it watches or how often.

### Input in a search pill

`<input>` has **no default inner padding** and paints text at the top of its
box. A single-line input vertically centers its text when given extra height.
Set `padding` on the input style or on a parent wrapper. When the input has
`borderRadius`, text clips to the rounded shape automatically.

```tsx
<div style={{
  display: 'flex',
  flexDirection: 'row',
  alignItems: 'center',
  height: 32,
  paddingLeft: 10,
  paddingRight: 4,
  borderRadius: 16,
  backgroundColor: '#1a1a22',
  borderWidth: 1,
  borderColor: '#ffffff14',
}}>
  <input
    value={query}
    onChange={(e) => setQuery(e.value ?? '')}
    style={{ flexGrow: 1, minWidth: 0, fontSize: 13, color: '#e8e8ed' }}
  />
</div>
```

## Accessibility

GPUI talks to the **macOS AX tree**, Windows UIA, and Linux AT-SPI through
AccessKit. GPUIX maps React props onto that API. A node is in the tree only
when it has **both** a GPUI id (always set) and a **role**.

Prop names match React DOM. Role **values** are ARIA tokens, not AccessKit
PascalCase. `"none"` and `"presentation"` produce no node.

```tsx
<div
  role="button"
  aria-label="Delete note"
  aria-description="Removes this note"
  aria-id="notes.delete"
  onClick={remove}
>
  Delete
</div>
```

| Prop               | GPUI / AccessKit                          |
| ------------------ | ----------------------------------------- |
| `role`             | `.role(Role::…)`                          |
| `aria-label`       | accessible name                           |
| `aria-description` | extra description after name, role, value |
| `aria-id`          | `AXIdentifier` / UIA AutomationId         |
| `aria-expanded`    | expanded state                            |
| `aria-selected`    | selected state                            |
| `aria-valuetext`   | string value                              |
| `aria-level`       | heading level                             |

Native defaults, so common elements are not silent:

| Element       | Default role            | Name / value                         |
| ------------- | ----------------------- | ------------------------------------ |
| `<text>`      | `Label`                 | content as `aria-valuetext`          |
| `<input>`     | `TextInput`             | `value` and `placeholder`            |
| `<textarea>`  | `MultilineTextInput`    | `value` and `placeholder`            |
| `<img>`       | `Image`                 | `alt` as `aria-label`                |

An explicit `role` wins over those defaults. A clickable `div` is **not** a
button until you set `role="button"`. `onClick` registers AccessKit `Click`,
so VoiceOver Press fires the same JS `click` handler.

The browser / wasm renderer has no AccessKit adapter. These props are
no-ops there.

## Focus and keyboard navigation

Focus is a **native GPUI concept**. GPUIX connects stable React element IDs to
persistent `gpui::FocusHandle` values, so focus survives React rerenders:

```text
React <div tabIndex={0}>
            │
            ▼
Retained element ID ► persistent gpui::FocusHandle ► keyboard/action dispatch
            ▲
            │
      React rerenders
```

Inputs and textareas are tab stops automatically. Add `tabIndex` to a `div` when
it should participate in explicit focus traversal:

```tsx
<div
  tabIndex={0}
  onFocus={() => setActive(true)}
  onBlur={() => setActive(false)}
  onKeyDown={(event) => {
    if (event.key === 'enter') submit()
  }}
>
  Submit
</div>
```

| Prop | Behavior |
|---|---|
| `tabIndex={0}` | Joins the normal focus traversal order |
| `tabIndex={n}` | Uses `n` as its GPUI tab-order index |
| `tabIndex={-1}` | Skipped by focus traversal, but focusable by click or renderer API |
| `autoFocus` | Takes focus once, when its native focus handle is created |

A primary press on a focusable element, or any of its descendants, moves focus
to that element before the click callback runs. A primary press outside every
focusable subtree clears focus, so the next traversal starts at the first tab
stop. Use `style.focus` for an indicator that appears after pointer and keyboard
focus; use `style.focusVisible` when it should appear only for keyboard focus.

### Element keyboard callbacks

`onKeyDown` fires for the focused element and then for ancestors that declare
`onKeyDown`, following GPUI's focus dispatch path. `onKeyUp` follows the same
path when the key is released. Adding either callback creates the element's
native focus handle.

```tsx
<div
  autoFocus
  tabIndex={0}
  onKeyDown={(event) => {
    console.log(event.key, event.keyChar, event.modifiers, event.isHeld)
  }}
  onKeyUp={(event) => {
    console.log(`${event.key} released`)
  }}
>
  Focused target
</div>
```

GPUI dispatches matching key actions before raw keyboard callbacks. If an
action consumes the key, `onKeyDown` does not fire.

### Tab moves focus by default

**Tab** and **Shift+Tab** move focus through the tab order, like a browser. The
default runs after every `onKeyDown` handler of that keystroke, so any handler
can cancel it:

```tsx
<div
  tabIndex={0}
  onKeyDown={(event) => {
    if (event.key !== 'tab') return
    event.preventDefault() // this Tab stays here
    insertIndent()
  }}
/>
```

Key events work like one DOM event bubbling to `window`:

| Call | Effect |
|---|---|
| `event.preventDefault()` | Cancels the default. Tab does not move focus |
| `event.stopPropagation()` | Skips ancestor `onKeyDown` and the window `onKeyDown`. The default still runs |
| `event.defaultPrevented` | True after any earlier handler of this keystroke prevented it |

Tab never types a tab character into `<input>` or `<textarea>`, also like a
browser. An editor that wants one calls `preventDefault()` and inserts it.

Turn the default off for the whole window with `tabNavigation: false`:

```tsx
render(<App />, { tabNavigation: false })
```

```
keystroke ► GPUI actions ► element onKeyDown (focused → ancestors) ► render({ onKeyDown }) ► default
                                   preventDefault() anywhere here cancels ─────────────────────┘
```

GPUI finishes the native dispatch before JavaScript runs, so these calls change
what GPUIX does next. They cannot stop a GPUI action that already consumed the
key.

### Renderer keyboard callbacks

Pass `onKeyDown` or `onKeyUp` to `render()` for a window-level listener. It
fires after element callbacks for raw keys that no GPUI action consumed, and
before the Tab default. It receives the renderer as its second argument:

```tsx
render(<App />, {
  onKeyDown(event, renderer) {
    if (event.key === 'k' && event.modifiers?.cmd) openPalette()
  },
})
```

### Imperative focus

`focusNext()` and `focusPrevious()` map directly to GPUI's
`window.focus_next()` and `window.focus_prev()`.
`focusNextWithin(id)` / `focusPreviousWithin(id)` wrap inside that subtree.
`getFocusedElementId()` returns the host id, or `null`. Browser focus requests made
while WebGPU opens are queued and applied after the first focus handles exist. If
several requests arrive before that render, the latest request wins.

Use a ref for imperative focus:

```tsx
const buttonRef = useRef<{ id: number }>(null)

function focusButton() {
  if (buttonRef.current) renderer.focusElement(buttonRef.current.id)
}

<div ref={buttonRef} tabIndex={-1}>Focused on demand</div>
```

Adding `onKeyDown`, `onKeyUp`, `onFocus`, or `onBlur` creates a persistent focus
handle. Add `tabIndex` as well when the element must be reachable through focus
traversal. Removing `tabIndex` removes the element from that order.

## Headless controls

The built-in controls are **unstyled primitives**, not a fixed component
library. Use them like Radix primitives in shadcn: import a primitive namespace,
wrap and style it in a local file, then import those local components throughout
the app.

```text
@gpuix/react/select ► components/ui/select.tsx ► application screens
  native behavior       local styles/variants       product-specific use
```

Each primitive has a dedicated namespace entry point:

| Import | Main parts |
|---|---|
| `@gpuix/react/button` | `Button`, `buttonProps` |
| `@gpuix/react/select` | `Root`, `Trigger`, `Value`, `Content`, `Item` |
| `@gpuix/react/combobox` | `Root`, `Input`, `Content`, `List`, `Item`, `Empty` |
| `@gpuix/react/tooltip` | `Provider`, `Root`, `Trigger`, `Content` |
| `@gpuix/react/dialog` | `Root`, `Trigger`, `Portal`, `Backdrop`, `Popup`, `Title`, `Description`, `Close` |
| `@gpuix/react/floating` | `FloatingLayer`, `renderSlot` |

### Build a local Select

Create `components/ui/select.tsx`. This file is application code, so it can be
copied and changed without waiting for GPUIX to add a theme option:

```tsx
import * as React from 'react'
import * as SelectPrimitive from '@gpuix/react/select'

export const Select = SelectPrimitive.Root
export const SelectValue = SelectPrimitive.Value
export const SelectGroup = SelectPrimitive.Group

export const SelectTrigger = React.forwardRef<
  React.ElementRef<typeof SelectPrimitive.Trigger>,
  SelectPrimitive.SelectTriggerProps
>(({ style, ...props }, ref) => (
  <SelectPrimitive.Trigger
    ref={ref}
    {...props}
    style={(state) => ({
      width: 220,
      height: 36,
      padding: 8,
      backgroundColor: state.open ? '#334155' : '#1e293b',
      borderRadius: 8,
      ...(typeof style === 'function' ? style(state) : style),
    })}
  />
))

export const SelectContent = React.forwardRef<
  React.ElementRef<typeof SelectPrimitive.Content>,
  SelectPrimitive.SelectContentProps
>(({ style, ...props }, ref) => (
  <SelectPrimitive.Content
    ref={ref}
    sideOffset={6}
    {...props}
    style={{
      width: 220,
      maxHeight: 240,
      overflowY: 'scroll',
      padding: 4,
      backgroundColor: '#0f172a',
      borderRadius: 8,
      ...style,
    }}
  />
))

export const SelectItem = React.forwardRef<
  React.ElementRef<typeof SelectPrimitive.Item>,
  SelectPrimitive.SelectItemProps
>(({ style, ...props }, ref) => (
  <SelectPrimitive.Item
    ref={ref}
    {...props}
    style={(state) => ({
      padding: 8,
      opacity: state.disabled ? 0.4 : 1,
      backgroundColor: state.highlighted
        ? '#334155'
        : state.selected
          ? '#1e3a5f'
          : '#0f172a',
      ...(typeof style === 'function' ? style(state) : style),
    })}
  />
))
```

Pass **`items`** on `Root` when `SelectValue` should show a label while the
menu is closed. Keyboard nav reads the mounted `SelectItem` children. A styled
wrapper around `Item` is fine. Without `items`, `SelectValue` shows the raw
value.

```tsx
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from './components/ui/select'

const models = [
  { value: 'sonnet', label: 'Sonnet' },
  { value: 'opus', label: 'Opus' },
]

<Select items={models} value={model} onValueChange={setModel}>
  <SelectTrigger>
    <SelectValue placeholder="Select a model" />
  </SelectTrigger>
  <SelectContent>
    <SelectGroup>
      {models.map((item) => (
        <SelectItem key={item.value} value={item.value}>
          {item.label}
        </SelectItem>
      ))}
    </SelectGroup>
  </SelectContent>
</Select>
```

The trigger is a tab stop, also with `asChild`, unless the part or its child
sets its own `tabIndex`. Opening the Select focuses its content. `Up`, `Down`,
`Ctrl+P`, `Ctrl+N`, `Enter`, and `Escape` control the menu. Escape goes through
the [layer stack](#escape-closes-the-top-layer). The popup is modal
like Base UI: Tab does not leave it. Closing with the keyboard or a selection
restores focus to the trigger. A press outside closes it and leaves focus where
the press put it. Disabled items are skipped.

GPUI does not bubble clicks. Use `asChild` when a styled row paints the item
fill, so that row becomes the real hit target:

```tsx
<SelectItem value="opus" asChild>
  <MenuRow>Claude Opus 4.6</MenuRow>
</SelectItem>
```

The child must forward its ref and host props. `ComboboxItem` supports the same
pattern.

### Style Combobox and Tooltip the same way

Start their local files from namespace imports too:

```tsx
// components/ui/combobox.tsx
import * as ComboboxPrimitive from '@gpuix/react/combobox'

// components/ui/tooltip.tsx
import * as TooltipPrimitive from '@gpuix/react/tooltip'
```

The application still uses compound components, not one large configuration
object:

```tsx
<ComboboxPrimitive.Root items={['Next.js', 'SvelteKit', 'Astro']}>
  <ComboboxPrimitive.Input style={{ width: 220, height: 36, padding: 8 }} />
  <ComboboxPrimitive.Content style={{ width: 220 }}>
    <ComboboxPrimitive.Empty>No frameworks found.</ComboboxPrimitive.Empty>
    <ComboboxPrimitive.List>
      {(item) => (
        <ComboboxPrimitive.Item key={item} value={item}>
          {item}
        </ComboboxPrimitive.Item>
      )}
    </ComboboxPrimitive.List>
  </ComboboxPrimitive.Content>
</ComboboxPrimitive.Root>
```

```tsx
<TooltipPrimitive.Provider delayDuration={350}>
  <TooltipPrimitive.Root>
    <TooltipPrimitive.Trigger asChild>
      <div tabIndex={0} style={{ padding: 8 }}>Copy</div>
    </TooltipPrimitive.Trigger>
    <TooltipPrimitive.Content side="top" sideOffset={6}>
      Copy message
    </TooltipPrimitive.Content>
  </TooltipPrimitive.Root>
</TooltipPrimitive.Provider>
```

Combobox uses the native input for text editing, IME, clipboard, and focus.
Focus leaving the input closes the popup, so a Tab that moves focus closes it and
a prevented Tab keeps it open. Combobox and Tooltip triggers
are tab stops like the Select trigger. Tooltip `asChild` preserves the child ref
and merges trigger behavior into that host element. The child's own handlers
run first. All floating content uses GPUI's deferred `anchored()` layer,
snaps inside the window, and occludes controls behind it.

### Overlay menus

Menus, tooltips, and dialogs must use **`SelectContent`**, **`ComboboxContent`**,
or `<anchored deferred>`. Those paint in a later pass, on top of
`<virtual-list>` and the rest of the page.

A `position: "absolute"` card that overflows out of the composer sits **under**
the virtual list. The list paints after the composer, so you still see the
markdown through the menu, and clicks hit the text behind it.

```tsx
<Select items={[{ value: 'flash', label: 'DeepSeek V4 Flash' }]} value={model} onValueChange={setModel}>
  <div style={{ position: 'relative' }}>
    <SelectTrigger>
      <SelectValue />
    </SelectTrigger>
    <SelectContent side="top" sideOffset={4} style={{ backgroundColor: '#232323' }}>
      <SelectItem value="flash">DeepSeek V4 Flash</SelectItem>
    </SelectContent>
  </div>
</Select>
```

Give every overlay an **opaque** fill (`#232323`, not `#23232399`).
`FloatingLayer` defaults to `#1A1A1A`. Item rows should use the same solid
color, or a solid hover color. A `#00000000` child on a blurred window punches
through Metal to the desktop.

A raw `<anchored>` with no fill in its style paints `#1A1A1A`. Set
`backgroundColor: "transparent"` to paint nothing, as `Dialog.Portal` does.

`fill="window"` makes an `<anchored>` cover the whole window, like
`Dialog.Portal`. Native reads the viewport size every frame, so the layer
follows a resize in the same frame. It ignores `position`, `side`, `align`,
`anchor`, `offset`, and `fit`.

```tsx
<anchored fill="window" style={{ backgroundColor: 'transparent' }}>
  <div style={{ position: 'absolute', top: 0, right: 0, bottom: 0, left: 0 }} />
</anchored>
```

`FloatingLayer` copies uniform and per-corner border radii to its anchored
surface, so rounded Select, Combobox, and Tooltip content does not show square
corners behind it. It also puts `visibility` and `opacity` on that outer surface
so the fallback fill follows them without multiplying nested opacity.
`pointerEvents: "none"` disables the anchored occluder. Backgrounds, borders,
shadows, overflow, and layout remain on the inner content to avoid double paint
or changed popup geometry.

A `div` that paints a fill, or that is positioned, blocks clicks and hovers
behind it. The **wheel still passes**, so a pannable canvas can place its items
absolutely and keep panning.

Set **`pointerEvents: "auto"`** on an element that must swallow the wheel too,
like a modal backdrop. `<anchored>` occludes by default and has its own
`occlude` prop, so menus and tooltips need neither.

> [!IMPORTANT]
> The wheel does not bubble the way DOM events do. GPUI hit-tests one flat list
> of painted boxes, so the wheel reaches **any** scroller behind the element,
> not only an ancestor. An absolute card floating over an unrelated scroll pane
> will scroll that pane. Give a real overlay `pointerEvents: "auto"`.

`pointerEvents: "none"` means the element inserts **no hitbox**, so it blocks
nothing behind it. It does not disable the listeners on that same element, and
it does not inherit, so children keep their own hitboxes.

A filled child of a click target (switch thumb, radio dot, check icon) needs
**`pointerEvents: "none"`**, or it eats the parent's click. For Select and
Combobox rows, use the item primitive's `asChild` prop instead.

### Portals

`createPortal(children, target)` mounts `children` as the children of an element
that is already mounted, wherever the calling component sits in the tree. Use it
for a toast layer, a drag preview, or any content that belongs to another part of
the window. Context still flows from the caller, as in React DOM.

Take `target` from a `ref` and render the portal once it is set. A portal into an
element that has not mounted has nowhere to attach.

```tsx
import { createPortal, type PublicInstance } from '@gpuix/react'

function Screen() {
  const [layer, setLayer] = useState<PublicInstance | null>(null)
  return (
    <>
      <div ref={setLayer} style={{ position: 'absolute', top: 0, right: 0, bottom: 0, left: 0 }} />
      <Sidebar>{layer && createPortal(<Toast />, layer)}</Sidebar>
    </>
  )
}
```

The portal's children are appended after whatever the target already holds, and
React keeps them in key order among themselves. `target` must belong to the same
root as the component that calls `createPortal`.

For floating menus that must paint above a `<virtual-list>`, use
[`<anchored>`](#overlay-menus) rather than a portal: a portal changes where
elements live in the tree, not the order gpui paints them in.

### Measure an element

`getElementBounds(id)` returns the last painted box, or `null` if that node did
not paint. It works on the live `GpuixRenderer` and on the test renderer.
Bounds are recorded during **paint**, so read them after a frame, not in the
same commit as mount. The box is the element's border box, like a DOM
`getBoundingClientRect`.

```tsx
const box = renderer.getElementBounds?.(ref.current.id)
// { x, y, width, height }
```

### Find what is under a point

`getElementsAt(x, y)` returns the ids of the elements whose last painted box
holds a window point, topmost first, like the DOM's `elementsFromPoint`. It
works on the live `GpuixRenderer` and on the test renderer.

```tsx
const [topmost] = renderer.getElementsAt?.(event.x, event.y) ?? []
```

It answers from the last frame, so an element that did not paint (hidden, or
outside a virtual list's window) is never listed. `overflow: hidden` and
`scroll` clip what lies outside them, `pointer-events: none` is skipped (and
inherited, until a child sets `auto`), and a deferred
[`<anchored>`](#overlay-menus) layer comes first, ordered by `priority`,
because gpui paints it after the tree and outside the clip of its ancestors.
Beyond that, tree order is paint order: gpuix has no z-index.

### Button

GPUIX has no native `<button>`, so a `div` with `onClick` is not reachable with
Tab and ignores the keyboard. `Button` is the [Base UI Button](https://base-ui.com/react/components/button):

```tsx
import { Button } from '@gpuix/react/button'

<Button onClick={save} disabled={saving} style={(state) => ({ opacity: state.disabled ? 0.5 : 1 })}>
  Save
</Button>
```

| Behavior | Detail |
|---|---|
| Tab stop | `tabIndex` 0, `role="button"` |
| `onClick` | Press, **Enter** on key down (not on repeat), **Space** on key up |
| `disabled` | No `onClick`, leaves the Tab order |
| `focusableWhenDisabled` | Stays in the Tab order while disabled, for a busy "Saving…" button |
| `asChild` | Merges the behavior into your own element |
| `style` | Object, or a function of `{ disabled }` |

`buttonProps(behavior)` returns the same props for your own parts.
`Dialog.Trigger` and `Dialog.Close` are built on it.

### Dialog

Same parts as [Base UI Dialog](https://base-ui.com/react/components/dialog):

```tsx
import * as Dialog from '@gpuix/react/dialog'

<Dialog.Root>
  <Dialog.Trigger>Settings</Dialog.Trigger>
  <Dialog.Portal>
    <Dialog.Backdrop style={{ backgroundColor: '#00000080' }} />
    <Dialog.Popup style={{ width: 420, padding: 16, backgroundColor: '#232323' }}>
      <Dialog.Title>Settings</Dialog.Title>
      <Dialog.Close>Done</Dialog.Close>
    </Dialog.Popup>
  </Dialog.Portal>
</Dialog.Root>
```

| Part | Behavior |
|---|---|
| `Root` | `open`, `defaultOpen`, `onOpenChange`, `modal` (default `true`), `disablePointerDismissal` |
| `Trigger` | Tab stop. Click, Enter, or Space opens |
| `Portal` | Full-window deferred layer (`<anchored fill="window">`). Follows a resize in the same frame. Paints over `<virtual-list>`. Centers its children by default. Modal: blocks clicks and the wheel behind it |
| `Backdrop` | Press closes the dialog |
| `Popup` | Moves focus in on open and out on close. Modal: Tab and Shift+Tab stay inside |
| `Close` | Tab stop. Click, Enter, or Space closes |

`initialFocus` and `finalFocus` on the Popup choose where focus goes, like
Base UI:

```tsx
<Dialog.Popup initialFocus={searchRef} finalFocus={composerRef}>
```

| Value | `initialFocus` (open) | `finalFocus` (close) |
|---|---|---|
| unset / `true` | The popup itself, so the first Tab enters it | The trigger, else the element focused when the popup opened |
| ref or element | That element | That element |
| `false` | Focus stays | Focus stays |
| function | Returns one of the above. `null` means the default | Same |

The default for `initialFocus` differs from Base UI, which picks the first
tabbable element. GPUI's tab order exists only after the popup has painted,
so GPUIX focuses the popup and lets the first Tab walk that order.

A dialog opened from app state, with no `Trigger`, still returns focus: the
Popup records the focused element before it mounts.

`initialFocus` beats an `autoFocus` inside the popup. Pass the field as
`initialFocus` instead.

Nested dialogs follow the layer stack. When both open in one update, the inner
one takes focus. When both close in one update, focus goes to the outer one's
return target.

A Select or Tooltip inside the Popup opens above it, and Escape closes it first.

### Escape closes the top layer

Every open Dialog popup, Select, Combobox, and Tooltip is on one **layer stack**
per window. Escape closes only the most recently opened layer, even when nothing
is focused. It is a default action, like Tab, so any `onKeyDown` can keep it
open:

```tsx
<Dialog.Popup
  onKeyDown={(event) => {
    if (event.key === 'escape' && dirty) event.preventDefault()
  }}
/>
```

A custom overlay joins the same stack with `DismissableLayer`. Mount it only
while the overlay is open:

```tsx
import { DismissableLayer } from '@gpuix/react' // or '@gpuix/solid'

{open && (
  <DismissableLayer onEscapeKeyDown={() => setOpen(false)}>
    <anchored deferred>{/* overlay */}</anchored>
  </DismissableLayer>
)}
```

A layer mounted inside another is always above it, even when both open in the
same commit. `DismissableLayer` also takes `initialFocus()` and
`finalFocus(previous)`, which return an element id or `null`. The stack calls
them in stack order, so only the top layer takes focus on open.

Framework-free code uses `pushDismissLayer(renderer, layer, { previousFocus })`
with a `parent` field, and calls the returned function when the layer closes.

### Trap Tab inside a custom panel

`Dialog.Popup` already does this. For your own panel, prevent the default Tab,
then wrap inside it with `focusNextWithin` / `focusPreviousWithin`.

```tsx
function onKeyDown(event: KeyEvent) {
  if (event.key !== 'tab' || !panel) return
  event.preventDefault()
  if (event.modifiers?.shift) renderer.focusPreviousWithin?.(panel.id)
  else renderer.focusNextWithin?.(panel.id)
}

<div ref={setPanel} onKeyDown={onKeyDown}>
  <div tabIndex={0} autoFocus>Ok</div>
  <div tabIndex={0}>Cancel</div>
</div>
```

## Text selection

Every text GPUIX paints is **selectable and copyable**, including text inside
`<code>`, `<diff>` and `<markdown>`. A drag that starts in a heading and ends
inside a fenced code block selects everything between; Cmd+C copies it joined in
document order.

There is nothing to opt into. A tap does not select. Only a drag does.
To opt *out* — toolbars, buttons, line-number gutters — set
`userSelect: "none"`, which inherits like the CSS property:

```tsx
<div style={{ userSelect: 'none' }}>
  <text>toolbar label, never selected</text>
</div>
```

![Text selected across markdown blocks](./docs/images/selection.png)

Read the selection from the renderer, or react when it changes:

```tsx
render(<App />, {
  onSelectionChange(event) {
    setCopied(event.value ?? '')
  },
})

renderer.getSelectedText()   // joined text, or null
renderer.clearSelection()
```

`onSelectionChange` is a **window-level** callback on `render()` / `createRoot()`,
the same attachment as `onKeyDown`. Text selection is app-wide, not per element.
It fires once when the selected ranges change, including a clear to empty
(`value` is then omitted). An unchanged frame does not fire.

The payload is a normal `EventPayload`. `value` is the joined selected text.

Selection works because each painted text element registers itself into a
per-frame registry in **paint order**, which is document order. A drag anchored
in one element resolves against that registry into per-element spans: partial in
the anchor and head, whole for everything between.

<details>
<summary>Why not one big text element, like Zed?</summary>

Zed's markdown selects continuously because its whole document is a single
element over one text model. GPUIX renders a *tree* of text elements, so it
rebuilds that continuity at paint time instead. The mechanism is ported from
[Comet](https://github.com/zeronsh/comet) (MIT), which faced the same problem.
</details>

## Text highlighting and search

The **`highlight` prop** paints a background wash behind matched text. Put it on
any element and it applies to that element's subtree, so the root searches the
window and a container searches only that container.

```tsx
<div highlight={{ query: 'fox' }}>
  <text>the quick brown fox</text>
</div>
```

It reaches `<text>`, `<code>`, `<markdown>` and `<diff>` with no extra props,
because every string GPUIX paints goes through the same funnel.

### A find bar

`useTextSearch` owns the cursor and the count. `next` and `previous` are plain
event handlers, so nothing here needs an effect.

```tsx
import { useTextSearch } from '@gpuix/react'

function Find() {
  const [query, setQuery] = useState('')
  const search = useTextSearch({ query })

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1 }}>
      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
        <input value={query} onChange={(e) => setQuery(e.value ?? '')} />
        <text>{search.total === 0 ? 'No results' : `${search.active + 1}/${search.total}`}</text>
        <div onClick={search.previous}><text>↑</text></div>
        <div onClick={search.next}><text>↓</text></div>
      </div>

      <div {...search.props} style={{ flex: 1 }}>
        <Transcript />
      </div>
    </div>
  )
}
```

### Explicit ranges

When you already have offsets, from an LSP range or your own model, pass them
instead of a query. They are `[start, end)` in **UTF-16 code units**, the units
`indexOf` and `RegExp.exec` return.

```tsx
<div highlight={{ ranges: [[6, 11]], color: '#f43f5e55' }}>
  <text>Hello {name}!</text>
</div>
```

A pair that splits a surrogate pair is **rejected**, never snapped. Ranges index
retained text only; native elements build their strings in Rust, so use `query`
for those.

### Options

| field | meaning |
|---|---|
| `query` | substring to match, case-insensitive by default |
| `caseSensitive` | exact case only |
| `wholeWord` | neither neighbour may be alphanumeric or `_` |
| `ranges` | explicit `[start, end)` UTF-16 pairs |
| `color` / `activeColor` | any CSS colour; defaults come from the theme |
| `activeIndex` | which match gets `activeColor`, for a find cursor |
| `matchIndexOffset` | matches before this subtree; only for virtualized content |
| `radius` | corner radius of the wash, default 2 |

Pass an **array** to paint several at once, for example search matches plus a
persistent mention tint. Later entries draw on top.

### Matching rules

Matches are **non-overlapping** and leftmost-first. Case-insensitive matching
uses Unicode **lowercasing**, not full case folding, so `ﬀ` does not match `ff`.
A word boundary is any code point that is not Unicode Alphabetic, a digit,
or `_`.

A match never crosses a line, exactly like browser find. It **does** cross the
several host nodes React creates for one interpolated line, which matters more
than it sounds:

```tsx
// React makes 3 host text nodes here. `Hello Tommy` still matches.
<div highlight={{ query: 'Hello Tommy' }}>
  <text>Hello {name}!</text>
</div>
```

The nearest declaration wins, so a nested `highlight` replaces its ancestor's
for that subtree.

**`userSelect: "none"` does not opt out of search.** A browser still finds that
text, so GPUIX still highlights it. Only element chrome, a code gutter or a diff
file header, is excluded.

<details>
<summary>Searching a virtual list</summary>

`<virtual-list>` never builds off-screen rows, so native can only see the
mounted window. Two things follow, and both are the app's job because the app
owns the row data.

**Count the matches yourself** with `findRanges`, which runs the same algorithm
as the native matcher on a string you give it.

**Say where your window starts**, as a count of **matches** above it, not a row
index. Without it native numbers the mounted rows from zero, `activeIndex` means
"the nth visible match", and the find cursor lands on the wrong row.

Both numbers travel together in `matches`, because supplying one without the
other is always wrong.

```tsx
import { findRanges, useTextSearch } from '@gpuix/react'

// One entry per row, so a prefix sum gives both numbers.
const perRow = useMemo(
  () => rows.map((row) => findRanges({ text: row.text, query }).length),
  [rows, query],
)

const search = useTextSearch({
  query,
  matches: {
    total: perRow.reduce((n, count) => n + count, 0),
    indexOffset: perRow.slice(0, windowStart).reduce((n, count) => n + count, 0),
  },
})

// search.next() moves the cursor; you do the scrolling
listRef.current.scrollToItem(rowOfMatch(search.active))
```

`findRanges` matches the native algorithm for the **same** string. Call it on
the same logical lines native paints: adjacent text nodes of one parent are one
line, and `<markdown>` paints inline runs rather than its source.
</details>

<details>
<summary>Why a wash and not gpui's HighlightStyle</summary>

`HighlightStyle.background_color` is painted natively by gpui, but only with
square corners, and it cannot report the boxes it drew. GPUIX paints quads from
`range_rects`, the same helper selection and inline-code pills use, so a
soft-wrapped match is one box per visual row and `getPaintedHighlights()` can
assert the geometry without a screenshot. Zed's own editor paints search
highlights manually for the same reason.
</details>

## Native text components

Three elements render text with Syntect syntax highlighting computed in
Rust. Colours come from a theme prop, so a late-arriving highlight recolours runs
without ever changing layout.

### `<code>`

A syntax-highlighted code block. One row per line at an exact line height, so the
block's height is known before highlighting runs.

It paints **no surface of its own**: no fill, border, radius, padding or language
header. `style` is the surface, so the card look is yours.

```tsx
<code
  code={source}
  language="typescript"        // or path="src/app.ts" to detect from extension
  showLineNumbers
  style={{
    padding: 12,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#ffffff1f',
    backgroundColor: '#ffffff09',
  }}
/>
```

![A syntax-highlighted code block](./docs/images/code.png)

`fontFamily`, `fontSize`, `fontWeight`, `lineHeight` and `color` in `style` beat
the theme. Rows are a fixed height, so `fontSize` alone scales that height by the
theme's ratio; pass `lineHeight` to set it exactly.

Two things stay owned by the element: lines **never wrap**, and the block is its
own horizontal scroller. A long line pans on a horizontal wheel inside it, so
`whiteSpace` and `overflowX` in `style` do nothing.

For a language header, or any other chrome, wrap it in a `<div>` you own:

```tsx
<div style={{ display: 'flex', flexDirection: 'column', borderRadius: 10, overflow: 'hidden' }}>
  <div style={{ padding: 6, backgroundColor: '#ffffff09' }}>
    <text style={{ fontSize: 12, color: '#a3a3a3' }}>{language}</text>
  </div>
  <code code={source} language={language} style={{ padding: 12, minWidth: 0 }} />
</div>
```

`<markdown>` is different: it keeps its own fenced-block card, because a document
renderer owns its layout. Tune that card with the `mdCode*` metrics.

### `<diff>`

A unified diff viewer. It **flows** with its parent by default, so a parent
list can be the only scroller. Collapsing a file removes its rows rather than hiding
them, so a collapsed 10k-line file costs one row.

Use `maxLines` to keep a long patch short. Show more fires `onShowMore`. Clear
`maxLines` in that handler to reveal the rest.

Pass `scroll` and a **bounded height** only for a dedicated full-window viewer.
That path uses GPUI's `list()` and virtualizes. Do not nest it inside another
scroller. See [Scrolling](#scrolling).

```tsx
<diff
  patch={unifiedPatch}
  wordDiff                     // highlight only the tokens that changed
  maxLines={open ? undefined : 24}
  collapsedPaths={['pnpm-lock.yaml']}
  onShowMore={() => setOpen(true)}
  onToggleFile={(e) => toggle(e.value)}
  onLineClick={(e) => console.log(e.oldLine, e.newLine, e.value)}
/>
```

![A unified diff with word-level highlights](./docs/images/diff.png)

### `<markdown>`

GitHub-flavoured markdown: headings, lists, tables, block quotes, fenced code,
strikethrough, task lists, and autolinked bare URLs.

```tsx
<markdown source={readme} onLinkClick={(e) => open(e.value)} />
```

![Markdown with headings, lists, a table and a code fence](./docs/images/markdown.png)

### Theming

All three take the same optional `theme` prop. Every field layers on top of the
built-in dark theme, so overriding one token leaves the rest alone.
The default palette is now **Comet, tidied**: cool neutral surfaces, an emerald
interaction accent, and restrained syntax colours. The native inspector and
bundled Lua controls use this same palette, rather than independent hardcoded
colours. JavaScript React/Solid controls remain headless; these tokens do not
force a skin onto application-defined styles.

Shared optional `GpuixTheme` colour tokens are `surface`, `raised`, `field`,
`borderStrong`, `onAccent`, `selection`, `focusRing`, `rowSelected`, `rowHover`,
`rowPressed`, `danger`, `onDanger`, `dangerWash`, `backdrop`, `shadow`,
`scrollbarThumb`, `scrollbarThumbHover`, and `scrollbarThumbActive`, in addition
to the existing background, text, accent and syntax tokens. Inputs use
`selection` for their text-selection wash. Scrollbar colours remain available
for explicit `scrollbarColor` styling; native scrollers retain their existing
opt-in scrollbar behavior.

In Lua/LuaX, `gpuix.theme(overrides)` returns a complete palette and metrics
table; omit the argument for dark defaults or pass `{ appearance = "light" }`.
Overrides follow the same schema as the native `theme` prop. This is a snapshot,
not a global setter: construct it outside a render, then pass it to controls
through their optional `theme` prop. It works with both Lua rendering models.
The `Button`, `Checkbox`, `RadioGroup`, `Select`, `Combobox`, `Tooltip`, `Drawer`,
`DockLayout` and `Icon` modules accept that palette. Existing style props still
take precedence. Button, indicator and menu states now have consistent colour,
focus and disabled treatments; a custom style still owns its own presentation.

```lua
local palette = gpuix.theme({ appearance = "light", metrics = { inputHeight = 30 } })
local Button = require("gpuix.solid.button")
local Checkbox = require("gpuix.solid.checkbox")

<Button theme={palette}><text>Run</text></Button>
<Checkbox theme={palette} defaultChecked label="Enabled" />
```

The returned table includes resolved CSS colour strings, `fontSans`, `fontMono`,
`syntax`, `metrics`, `appearance`, and the composited `buttonHover` and
`buttonPressed` colours. Use it for application chrome as well as controls.
Passing the same palette as the root host element's `theme` prop makes the
native inspector follow that window's appearance and overrides. There is no
implicit component theme context or automatic live palette replacement.

Shared control metrics and defaults are `inputHeight: 26`, `inputRadius: 6`,
`menuRadius: 6`, `menuItemHeight: 24`, `controlGap: 8`, `controlPadding: 8`,
`controlIndicatorSize: 18`, `controlDotSize: 8`, and `controlRingWidth: 2`.
`scrollbarWidth: 6` and `scrollbarMinThumb: 20` are also exported for explicit
scrollbar styling. All are optional `theme.metrics` overrides.

```tsx
<code
  code={source}
  language="rust"
  theme={{
    appearance: 'dark',        // or 'light'
    accent: '#7c86ff',
    syntax: { keyword: '#f38ba8', string: '#a6e3a1' },
  }}
/>
```

**Layout numbers live in the theme too**, under `metrics`. Row heights, gutter
widths, paddings and the heading scale are props, not Rust constants, so tuning
the design is a React re-render and never a native rebuild.

```tsx
<diff
  patch={patch}
  theme={{
    metrics: {
      diffLineHeight: 26,
      diffGutterWidth: 48,
      mdHeadingSizes: [24, 19, 16, 14],
    },
  }}
/>
```

When `scroll` is on, `<diff>` virtualizes from these numbers without measuring,
so changing `diffLineHeight` also re-sizes the scroll model.

The same three components, retuned entirely from `metrics` with no rebuild:

![The components with enlarged metrics](./docs/images/metrics.png)

Languages bundled: Rust, TypeScript, TSX, JavaScript, JSX, Python, Go, JSON,
Bash, TOML, YAML, Markdown, HTML, CSS, C.

## Supported Elements

| Element         | Description                                      |
|-----------------|--------------------------------------------------|
| `div`           | Container with flexbox layout                    |
| `text`          | Text content, selectable                         |
| `code`          | Syntax-highlighted code block                    |
| `diff`          | Unified diff viewer. Flows by default            |
| `markdown`      | GitHub-flavoured markdown                        |
| `input`         | Native single-line text editor                   |
| `textarea`      | Native multiline, auto-growing text editor       |
| `virtual-list`  | Long collections; only visible rows are built    |
| `img`           | Local, data URL, or http(s) raster or SVG images  |
| `svg`           | Tintable monochrome SVG icons from source or disk |
| `anchored`      | Positioned overlay                               |
| `canvas`        | Custom drawing (planned)                         |

## Images and icons

`<img>` takes a **filesystem path, data URL, or http(s) URL**. Resolve local
files with `fileURLToPath` or `path.join`, encode in-memory bytes as base64, or
pass a remote URL and let GPUI fetch it.

### `<img>`

`<img>` paints through GPUI's image element. It loads **PNG, JPEG, WebP, GIF,
SVG, BMP, TIFF, ICO, and Netpbm** from disk, data URLs, or http(s). SVG here is a
full-colour image, not a tintable icon.

```tsx
<img
  src={fileURLToPath(new URL('./photo.png', import.meta.url))}
  objectFit="cover"
  style={{ width: 240, height: 140, borderRadius: 12 }}
/>
```

```tsx
const src = `data:image/png;base64,${Buffer.from(pngBytes).toString('base64')}`

<img src={src} style={{ width: 240, height: 140 }} />
```

```tsx
<img
  src="https://example.com/avatar.png"
  objectFit="cover"
  style={{ width: 48, height: 48, borderRadius: 24 }}
/>
```

Set **both** `width` and `height`. GPUI fetches and decodes on a background
task. The tree does not wait. Without a definite size the box is empty until
decode, then jumps to the bitmap size.

Data URLs support every image format listed above. Base64 and percent-encoded
payloads are accepted. Remote URLs use the same GPUI image cache as disk files.
They are not written to a temp file.

`objectFit` matches CSS: `"contain"` (default), `"cover"`, `"fill"`,
`"scaleDown"`, or `"none"`. An empty `src` or a failed load shows a fallback
placeholder instead of crashing. A URL that is still loading paints an empty
box of the declared size. There is no spinner.

`borderRadius` clips the bitmap. GPUI paints the image with those corner
radii. A parent `overflow: "hidden"` wrapper does **not** clip an `<img>`
child. Put the radius on the image.

```tsx
<img
  src={avatarUrl}
  objectFit="cover"
  style={{ width: 32, height: 32, borderRadius: 16 }}
/>
```

### Live images from a buffer

A data URL still works, but it base64-encodes the bytes into the mutation JSON.
For a waveform, a canvas dump, or any frame you already have in memory, push
**raw bytes** through the `<img>` ref. That call skips JSON.

`setImage` takes encoded **PNG, JPEG, WebP, GIF, SVG, BMP, TIFF, ICO, or
Netpbm**. `setImagePixels` takes packed **RGBA** by default. Prefer pixels for
a live waveform. There is no PNG encode, and no JSON.

Pass `{ format: 'bgra' }` when your source already produces **BGRA**. That is
GPUI's native order, so the upload skips a full per-pixel swizzle. ffmpeg
(`-pix_fmt bgra`), VideoToolbox, and node-canvas `toBuffer('raw')` all produce
it.

```ts
img.current?.setImagePixels(width, height, rgba)
img.current?.setImagePixels(width, height, bgra, { format: 'bgra' })
```

Do not compress frames before the call. A PNG or JPEG encode costs far more
than the copy it saves.

Call either from `useLayoutEffect` after mount. A later React `src` **change**
overwrites the pixels. Alpha is straight, not premultiplied.

There is **no density argument**. `width` and `height` on `setImagePixels` are
bitmap pixels. `style.width` and `style.height` are the layout box. On a retina
display, upload **2x** (or `devicePixelRatio`) the box size so GPUI does not
stretch one logical pixel into four screen pixels.

```tsx
import { createCanvas } from 'canvas'
import { useLayoutEffect, useRef } from 'react'
import type { ImgInstance } from '@gpuix/react'

function Waveform({ samples }: { samples: Float32Array }) {
  const img = useRef<ImgInstance>(null)

  useLayoutEffect(() => {
    const width = 1600
    const height = 160
    const canvas = createCanvas(width, height)
    const ctx = canvas.getContext('2d')
    ctx.fillStyle = '#1a1a2e'
    ctx.fillRect(0, 0, width, height)
    ctx.strokeStyle = '#5ca9ff'
    ctx.lineWidth = 2
    ctx.beginPath()
    for (let x = 0; x < samples.length; x++) {
      const y = height / 2 - samples[x]! * (height / 2 - 8)
      if (x === 0) ctx.moveTo(x, y)
      else ctx.lineTo(x, y)
    }
    ctx.stroke()
    img.current?.setImagePixels(width, height, canvas.toBuffer('raw'), {
      format: 'bgra',
    })
  }, [samples])

  return <img ref={img} objectFit="fill" style={{ width: 800, height: 80 }} />
}
```

node-canvas `toBuffer('raw')` is **BGRA** on little-endian machines (every
Apple Silicon, x86, and ARM64 desktop), with no row padding. It is
**premultiplied**, and GPUIX expects straight alpha. That is identical only for
opaque pixels, which is why the example fills the background first. For a
transparent canvas, use `getImageData().data` with the default `'rgba'` format.

The [waveform example](./examples/waveform.tsx) writes BGRA by hand, at 2x.

### `<svg>`

`<svg>` uses GPUI's **monochrome icon renderer**. Raw `source` works on desktop
and in the browser. Desktop apps can also use a local `src` path. The icon is
drawn as one shape and tinted with `style.color`.

For application icons, prefer **raw SVG source**. It works with both GPUIX
targets and lets a bundler embed each icon in the JavaScript bundle. Use `src`
only for a desktop app that intentionally ships loose asset files.

`src` is a filesystem path **or** a `data:image/svg+xml,…` URL. Vitest and some
Bun `import … with { type: 'file' }` bindings emit the data URL. GPUIX decodes
both.

`style.color` is required. Without it the icon does not paint. Prefer
`fill="#000"` or `stroke="#000"` in the file. `currentColor` in the SVG is not
the same as `style.color`.

#### Bun

Use Bun's [`text` loader](https://bun.sh/docs/bundler/loaders#text). The import
is a string containing the complete SVG, and `bun build` embeds it in the
bundle.

```tsx
import searchSvg from './assets/icons/search.svg' with { type: 'text' }

<svg
  source={searchSvg}
  style={{ width: 16, height: 16, color: '#b4b4b4' }}
/>
```

The chat example builds every sidebar and composer icon from raw SVG source this
way.

#### Node.js

For supported Node.js releases, read the icon once relative to the module. A
`URL` keeps the path correct across operating systems and avoids `__dirname`.

```tsx
import { readFileSync } from 'node:fs'

const searchSvg = readFileSync(
  new URL('./assets/icons/search.svg', import.meta.url),
  'utf8',
)

<svg
  source={searchSvg}
  style={{ width: 16, height: 16, color: '#b4b4b4' }}
/>
```

Node.js also has [text modules](https://nodejs.org/api/esm.html#text-modules),
but they currently require `--experimental-import-text`. Prefer
[`readFileSync`](https://nodejs.org/api/fs.html#fsreadfilesyncpath-options) until
text imports no longer need a runtime flag.

## Supported Events

| Event | Props | Payload fields |
|-------|-------|----------------|
| Click | `onClick` | `x`, `y`, `button`, `clickCount`, `isRightClick`, `modifiers` — primary button only |
| Aux click | `onAuxClick` | `x`, `y`, `clickCount`, `isRightClick`, `modifiers` — non-primary buttons |
| Mouse down | `onMouseDown` | `x`, `y`, `button`, `clickCount`, `modifiers` |
| Mouse up | `onMouseUp` | `x`, `y`, `button`, `clickCount`, `modifiers` |
| Mouse enter | `onMouseEnter` | `hovered` |
| Mouse leave | `onMouseLeave` | `hovered` |
| Mouse move | `onMouseMove` | `x`, `y`, `pressedButton`, `modifiers` |
| Click outside | `onMouseDownOutside` | `x`, `y`, `button`, `modifiers` |
| Key down | `onKeyDown` | `key`, `keyChar`, `isHeld`, `modifiers` |
| Key up | `onKeyUp` | `key`, `keyChar`, `modifiers` |
| Focus | `onFocus` | — |
| Blur | `onBlur` | — |
| Scroll | `onScroll` | `deltaX`, `deltaY`, `precise`, `touchPhase`, `modifiers` |
| Scroll change | `onScrollChange` | `scrollX`, `scrollY` — `overflow: "scroll"` containers, not `<virtual-list>` |
| Layout | `onLayout` | `width`, `height`, `x`, `y` — `<div>` and `<text>` only |
| File drop | `onFileDrop` | `paths`, `x`, `y` — Unicode filesystem paths from Finder or the OS |
| Change | `onChange` | `value` — `<input>` and `<textarea>` only |
| Submit | `onSubmit` | `value` — `<input>` always, `<textarea>` when `onSubmit` is set |
| Toggle file | `onToggleFile` | `value` (file path) — `<diff>` only |
| Show more | `onShowMore` | `value` (hidden line count) — `<diff>` only |
| Line click | `onLineClick` | `value`, `oldLine`, `newLine` — `<diff>` only |
| Link click | `onLinkClick` | `value` (URL) — `<markdown>` only |
| Selection change | `onSelectionChange` | `value` (joined selected text) — window-level on `render()` |

A Finder or OS file drop lands on the hovered element that lists
**`onFileDrop`**. `paths` is an array of absolute Unicode filesystem paths.
`x` and `y` are the drop point in window pixels. An empty drop, or a drop
that contains a non-Unicode path, does not fire.

Put the listener on a **`div`**, **`text`**, **`img`**, **`svg`**, **`input`**,
**`textarea`**, **`code`**, **`markdown`**, **`diff`**, or **`anchored`**.
`<virtual-list>` does not take this event. Wrap it:

```tsx
<div
  onFileDrop={(event) => openFiles(event.paths ?? [])}
  style={{ width: 400, height: 300 }}
>
  <virtual-list estimatedItemHeight={24}>{rows}</virtual-list>
</div>
```

**`onScroll`** reports wheel input: the delta, before GPUI has applied it.
**`onScrollChange`** reports the result, after any cause: the wheel, a
scrollbar drag, `scrollTo`, `scrollIntoView`, or content that shrank under the
offset. `scrollX` and `scrollY` are the pair `getScrollOffset` returns, 0 at the
start and negative as the content scrolls. The offset at the first paint is the
baseline and is not reported. Use `onVisibleRange` on a `<virtual-list>`.

```tsx
<div
  style={{ height: 300, overflow: 'scroll' }}
  onScrollChange={(event) => setStuck((event.scrollY ?? 0) < -80)}
>
  {rows}
</div>
```

**`onLayout`** is `ResizeObserver` for an element. It fires after the first paint
that has the listener and again each time the element's **size** changes, with
its border box: `width` and `height`, and `x` and `y` in window pixels. Moving
without resizing, as a row does when a list scrolls, fires nothing. Removing the
listener and adding it back reports the size again. An element with
`visibility: "hidden"` is not painted, so it reports nothing until it is shown.

```tsx
<div onLayout={(event) => setWidth(event.width ?? 0)} style={{ flex: 1 }} />
```

The event arrives after the frame that laid the element out, so a handler that
sets state paints the new size one frame later. Read it for decisions such as
which layout to render, not to position something against the element in the
same frame.

Keyboard and focus listeners create a persistent GPUI `FocusHandle`
automatically. A listener alone does not put a `div` in the Tab order; add
`tabIndex={0}` for that. Inputs and textareas already use tab index `0`.

`onMouseLeave` also fires when the pointer leaves the **window** without a final
move over the element, and the element's `hover` style ends with it.

A node that listens for both `onMouseDown` and `onMouseMove` **captures the
pointer**, like HTML [`setPointerCapture`](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture).
`onMouseMove` and `onMouseUp` keep firing after the pointer leaves the hitbox,
leaves the parent, and leaves the window. A node with only `onMouseDown` /
`onMouseUp` does not capture, so a click still ends if you release outside.

Capture is armed by the **press itself**, so put all three listeners on the
element the user grabs:

```tsx
<div
  style={{ cursor: 'grab', active: { cursor: 'grabbing' } }}
  onMouseDown={(e) => beginDrag(e)}
  onMouseMove={(e) => moveDrag(e)}
  onMouseUp={endDrag}
/>
```

A full-window overlay mounted on the press cannot replace this. The overlay does
not exist yet when the press happens, so it never arms capture, and a release
past the window edge is lost. Only the pressed element receives moves while the
gesture runs, and only the hovered element receives them otherwise, so the cost
is one event per pointer move.

Capture arms on the **left** button only. A right-button drag is not captured,
so it ends when the pointer leaves the element.

`onClick` fires on primary-button mouse-up. Use **`onAuxClick`** for the others,
and read `event.isRightClick`. `onMouseDown` and `onMouseUp` see every
button through `event.button` (`0` left, `1` middle, `2` right).

## Supported Styles

CSS-like styling via the `style` prop:

```tsx
<div style={{
  display: 'flex',
  flexDirection: 'column',
  gap: 8,
  padding: 16,
  backgroundColor: '#3b82f6',
  borderRadius: 8,
}}>
  <div style={{ color: '#ffffff', fontSize: 18 }}>
    Hello GPUI!
  </div>
</div>
```

> [!IMPORTANT]
> **GPUIX styles look like CSS but are not CSS.** A few differences trip
> everyone up on the first project:
>
> - **`div` is block, not flex.** Set `display: "flex"` before using
>   `flexDirection`, `gap`, `alignItems`, or `alignSelf`. Without it those
>   props are silently ignored.
> - **A flex child that must shrink needs `minWidth: 0`.** Same rule as CSS,
>   but easier to miss because there is no browser DevTools to inspect.
> - **No shorthand values.** `padding`, `margin`, and `border` take numbers.
>   CSS strings like `"0 16px"`, `"1px solid #fff"`, or `calc()` are ignored.
> - **`boxShadow` is a structured object**, not a CSS string. See below.
> - **No `<button>`.** Use `<div onClick>` with `cursor: "pointer"`.
> - **Do not nest `<text>` in `<text>`.** Adjacent `<text>` siblings merge
>   into one line. A `<text>` child of another `<text>` is a nested div.
> - **`<input>` has no default inner padding.** Set `padding` on the input
>   style, or pad the parent wrapper. The input clips to its own
>   `borderRadius` automatically.

**Layout:** `display` (`"flex"` | `"grid"`), `flexDirection`, `flexWrap`, `flexGrow`, `flexShrink`, `flexBasis`, `alignItems` (`"start"` | `"center"` | `"end"` | `"stretch"` | `"baseline"`), `alignSelf`, `alignContent`, `justifyContent` (adds `"space-between"`, `"space-around"` and `"space-evenly"`), `gap`, `rowGap`, `columnGap`, `gridTemplateColumns`, `gridTemplateRows`, `gridColumnMin`, `gridRowMin`

**Sizing:** `width`, `height`, `minWidth`, `minHeight`, `maxWidth`, `maxHeight` — accepts pixels (number) or percentages (string like `"100%"`). `aspectRatio` (width divided by height) sizes whichever axis has no definite size

**Spacing:** `padding`, `paddingTop/Right/Bottom/Left`, `margin`, `marginTop/Right/Bottom/Left`

**Position:** `position` (`"relative"` | `"absolute"` | `"fixed"`), `top`, `right`, `bottom`, `left` — `"fixed"` lays out like `"absolute"`, because GPUI has no scrolling document to be fixed against

**Visual:** `visibility` (`"visible"` | `"hidden"`), `background`, `backgroundColor`, `color`, `opacity`, `cursor`, `pointerEvents`, `borderRadius`, `borderTopLeftRadius`, `borderTopRightRadius`, `borderBottomLeftRadius`, `borderBottomRightRadius`, `borderWidth`, `borderTopWidth`, `borderRightWidth`, `borderBottomWidth`, `borderLeftWidth`, `borderColor`, `borderStyle` (`"solid"` | `"dashed"`), `boxShadow`, `foregroundBoxShadow`, `outlineWidth`, `outlineColor`, `outlineOffset`

### Cursors

`cursor` takes the CSS keyword. An unlisted keyword is ignored, like any other
invalid style value.

| Group | Keywords |
|---|---|
| Pointing | `default`, `auto`, `pointer`, `context-menu`, `not-allowed`, `no-drop` |
| Text | `text`, `vertical-text`, `crosshair` |
| Dragging | `grab`, `grabbing`, `move`, `all-scroll`, `alias`, `copy` |
| Resizing | `col-resize`, `row-resize`, `ew-resize`, `ns-resize`, `nwse-resize`, `nesw-resize`, `n-resize`, `e-resize`, `s-resize`, `w-resize`, `ne-resize`, `nw-resize`, `se-resize`, `sw-resize` |

```tsx
<div style={{ cursor: 'grab', active: { cursor: 'grabbing' } }} />
<div style={{ cursor: 'col-resize' }} />
```

### Colors

Every color-bearing style field accepts the same string grammar. GPUIX native
uses `csscolorparser` 0.8.3 and accepts:

- named colors and `transparent`;
- 3/4/6/8-digit hex, with or without `#`;
- `rgb()` / `rgba()`, `hsl()` / `hsla()`, `hwb()` / `hwba()`, and
  `hsv()` / `hsva()`;
- `lab()`, `lch()`, `oklab()`, and `oklch()`;
- `none` components and the parser's limited relative-color `from` / `calc()`
  forms.

Standard comma and modern space/slash alpha forms work. Values are converted
to hard-clipped sRGB before GPUI paints them. Invalid strings are ignored for
that property; they do not reject the full style object.

### Linear gradients

`background` accepts GPUI's native **two-stop linear gradient**. Angles follow
CSS: `0` points up and values increase clockwise. Stop positions use `0` to `1`.

```tsx
<div
  style={{
    background: {
      type: 'linear-gradient',
      angle: 90,
      stops: [
        { color: '#7c3aed', position: 0 },
        { color: '#06b6d4', position: 1 },
      ],
      colorSpace: 'oklab',
    },
    borderRadius: 12,
  }}
/>
```

`colorSpace` is optional and defaults to `"srgb"`. GPUI also supports
`"oklab"`. It does not support radial, conic, repeating, or gradients with
more than two stops.

`hsv()`, `hsva()`, and `hwba()` are parser extensions rather than CSS Color 4
standard functions. `color()`, platform/dynamic colors, and numeric color
integers are not accepted.

Theme values can use the same modern grammar:

```tsx
const theme = {
  surface: 'oklch(18% 0.02 260)',
  accent: 'oklch(67.3% 0.182 276.935)',
  text: 'oklch(96% 0 0)',
}

<div style={{ backgroundColor: theme.surface, borderColor: theme.accent }}>
  <text style={{ color: theme.text }}>Hello GPUIX!</text>
</div>
```

Limited relative-color forms can derive a new color from a base value:

```tsx
<div
  style={{
    backgroundColor: '#bad455',
    borderColor: 'oklch(from #bad455 calc(l - 0.15) calc(c * 0.7) h)',
  }}
/>
```

`boxShadow` accepts one structured shadow or an array of them, painted in the
order given. Its fields are `offsetX`, `offsetY`, `blurRadius`, `spreadRadius`,
`color`, and `inset`, which draws inside the border box:

```tsx
<div
  style={{
    boxShadow: {
      offsetX: 0,
      offsetY: 4,
      blurRadius: 12,
      spreadRadius: 0,
      color: '#00000033',
      inset: false,
    },
  }}
/>

<div
  style={{
    boxShadow: [
      { offsetX: 0, offsetY: 1, blurRadius: 2, spreadRadius: 0, color: '#0000004d' },
      { offsetX: 0, offsetY: 0, blurRadius: 0, spreadRadius: 1, color: '#ffffff1a', inset: true },
    ],
  }}
/>
```

`foregroundBoxShadow` accepts the same shapes but paints after the element's
descendants. It does not participate in layout, so an inset foreground shadow is
appropriate for a focus ring around a container with opaque children.

**Overflow:** `overflow`, `overflowX`, `overflowY` — `"hidden"` clips content, `"scroll"` creates a native scrollable container with persistent scroll state

**Text:** `fontSize`, `fontFamily`, `fontWeight`, `textAlign`, `lineHeight`, `whiteSpace`, `textOverflow`, `lineClamp`, `textDecoration` (`"underline"` | `"line-through"` | `"none"`)

**Selection:** `userSelect` (`"text"` | `"none"`), `selectionColor` — both inherit down the tree

**Focus:** `focus`, `focusVisible`. See [Focus styles](#focus-styles)

### Hover and active

`hover` and `active` are **nested style objects**. GPUI applies them natively
when the pointer is over the element or the mouse is down. There is no
JavaScript round trip.

```tsx
<div
  style={{
    backgroundColor: '#313244',
    borderRadius: 8,
    padding: 12,
    hover: { backgroundColor: '#45475a' },
    active: { backgroundColor: '#585b70' },
    focusVisible: {
      foregroundBoxShadow: {
        offsetX: 0,
        offsetY: 0,
        blurRadius: 0,
        spreadRadius: 2,
        color: '#60a5fa',
        inset: true,
      },
    },
  }}
>
  Press
</div>
```

Nesting is one level deep. A pseudo-style object cannot contain another
pseudo-style object.

They work on **every** element, including `<text>`, `<code>`, `<markdown>`,
`<diff>`, `<img>`, `<svg>` and the editors. The one exception is
`<virtual-list>`, whose `style` type rejects them: gpui's list has no
interactive identity to hold a hovered or pressed state, so put them on a
wrapping `<div>`.

### Focus styles

`focusVisible` is a nested style object, like `hover`. It applies while the
element has focus **and the last input was the keyboard**, like CSS
`:focus-visible`. GPUI applies it natively.

A mouse press never shows it, on text fields too. `focus` is the same kind of
nested style for any focus, a mouse press included, like CSS `:focus`.

```tsx
<div
  tabIndex={0}
  style={{
    borderRadius: 8,
    backgroundColor: '#313244',
    focusVisible: { outlineWidth: 2, outlineColor: '#89b4fa', outlineOffset: 2 },
  }}
/>
```

It needs a **focusable** element: `tabIndex`, a key or focus listener,
`<input>`, `<textarea>`, or a primitive such as `Button`.

**Default: everything else dims.** GPUIX draws no ring. While a control
(`Button`, a `tabIndex` div) has keyboard focus, every **other** focusable
element renders at 40% of its opacity. The focused one stays as it is, and you
see at a glance everything Tab can reach.

```
Tab  ► [ Save ]  (dim New)  (dim Search)  (dim input)
```

- A mouse press, a drag, or a mouse move of more than 8px ends it. Smaller
  jitter from a hand resting on the trackpad keeps it
- A focused `<input>` or `<textarea>` dims nothing: typing is keyboard input
  too, and the caret already shows focus
- The focused element's ancestors never dim, because opacity covers the subtree
- `focusVisible` and the dim are **independent**. An element with a ring from
  `focusVisible` still dims while another control has focus
- `style.keyboardFocusDim: false` keeps one element at full opacity.
  `Select.Content` and `Dialog.Popup` set it

```tsx
<div tabIndex={0} style={{
  focusVisible: { outlineWidth: 2, outlineColor: '#89b4fa' }, // when focused
}} />                                                         // dims otherwise
<div tabIndex={0} style={{ keyboardFocusDim: false }} />      // never dims
```

**Turn the dim off for the whole window.** Pass `keyboardFocusDim: false` to
`render()` (or `createTestRoot()`), then style focus yourself with
`focusVisible`.

```tsx
render(<App />, { keyboardFocusDim: false })
```

**Outline, not border.** `outlineWidth`, `outlineColor` and `outlineOffset` draw
a line outside the border box, like CSS `outline`. It takes **no layout space**,
so a ring you add with `focusVisible` moves nothing. A negative offset draws it
inside. It follows `borderRadius`. A parent with `overflow: "hidden"` clips it,
like in a browser.

> **Note: `white-space: pre` is not supported.** GPUI's text system only has `normal` (wraps) and `nowrap` (single line). To preserve newlines like HTML `<pre>`, split your text on `\n` in React and render each line as a separate `<text>` element in a flex column:
>
> ```tsx
> <div style={{ display: 'flex', flexDirection: 'column', fontFamily: 'Menlo' }}>
>   {code.split('\n').map((line, i) => (
>     <text key={i} style={{ whiteSpace: 'nowrap' }}>{line}</text>
>   ))}
> </div>
> ```

> **Note: GPUI defaults text color to black, not white.** Unlike CSS, GPUI does not inherit `color` from parent elements. Every `<text>` element that doesn't set an explicit `color` style will render as black — invisible on dark backgrounds. Always set `color` on your text elements or on a parent `<div>` (which applies `text_color` to all children in that subtree via GPUI's `Styled` trait).

## Automation

### Declarative UI scenarios

Suites run multiple cases in one native process. Between cases, `gpx` destroys
the Lua or QuickJS interpreter and creates a fresh interpreter and application
tree, while reusing the native host and existing startup windows. Hooks, stores,
module globals, timers and callbacks do not carry over. Old Lua events and HTTP
completions are generation-fenced; pending requests are cancelled when the old
interpreter is dropped. A fresh tree is painted before the next case starts.
Window positions and sizes are retained; windows opened only by the previous
case are closed. This is not a rollback of filesystem changes, remote services,
or native diagnostic history.

```sh
gpx test examples/scenarios/counter-suite.json --output test-results/counter
gpx test examples/scenarios/counter-suite.json --ui
```

This runs only the selected suite, not every test in the repository. The bundled
`counter-suite.json` exercises Lua's Solid-like runtime. For real JavaScript
frameworks running in embedded QuickJS, use:

```sh
gpx test examples/scenarios/react-counter-suite.json --ui
gpx test examples/scenarios/solid-counter-suite.json --ui
```

Each suite covers mouse activation, keyboard activation and state reset between
cases. The React and Solid counter fixtures explicitly style their background,
text and button surface; the shared Button primitives are headless and do not
supply these colors. Run all scenarios and suites in a directory with:

```sh
gpx test examples/scenarios/
gpx test examples/scenarios/ --ui
```

To test the embedded entry in an installed package, run the same command on
the packaged executable with `--packaged`:

```sh
"/path/to/GPUIX Solid.app/Contents/MacOS/GPUIX Solid" test \
  examples/scenarios-desktop/solid-workspace.json --packaged --output test-results/desktop
```

This mode uses the embedded manifest for every scenario in the run and
ignores the scenario's source `app` path. It requires a package built with
`test-support`. The runner opens the packaged app in the background in
production mode and uses a temporary, token-authenticated loopback API to
drive the UI. Ordinary application launches keep the API disabled.
`--viewport WIDTHxHEIGHT` requests a logical size for the app's first
startup window in packaged mode. It is subject to the host display's size
limits. For normal Lua/LuaX launches, `--width` and `--height` also apply
to the first startup window.

For a single-window packaged app, `--screenshot-command PATH` delegates
screenshot capture to a local executable. The runner passes the app process
ID and the destination PNG path as arguments. The command must finish after
writing the PNG and exit successfully. The desktop CI job uses this option
to capture the app's X11 client area in Xvfb.

Discovery is recursive, sorted by file path, and includes JSON documents with
an `app` and `tests` or `steps`. Other valid JSON (such as `tsconfig.json`) is
ignored. Invalid JSON or invalid scenarios abort before any app starts. Symlinks
and `.git`, `node_modules`, `target`, and `test-results` directories are skipped.
An empty directory is an error. A run supports up to 10000 cases total. Relative
app paths remain relative to each discovered file. Each file gets one native
app process, reused between its cases; different files run sequentially. App
startup/reset failures do not stop other files. Directory output contains
`suite-001/`, `suite-002/`, etc. plus combined root HTML/JSON reports; cases
include a `suite` name and a relative artifact `directory`. These commands do
not discover Rust unit tests or Bun/Node adapter tests.

The suite schema uses the same `schemaVersion`, `name`, `app` and `timeoutMs`
fields as a scenario, with `tests` instead of `steps`. Each test has a `name`,
`steps`, and optional `timeoutMs`. Suite and test names are nonempty, contain no
control characters, and are at most 1024 bytes. App paths are relative to the suite file.
`examples/scenarios/counter-suite.json` is a complete example. Cases run in order;
an assertion failure skips the remaining steps in that case but does not stop
later cases. A startup/reset failure fails the remaining cases rather than
running them with untrusted state. Reports include per-case reset durations,
separate case artifact directories, and combined HTML/JSON summaries. The suite
JSON separates `startupDurationMs` (launch to dev-server readiness), total
`durationMs`, each case's `resetDurationMs` (null for the first case), and the
case's execution `durationMs` (excluding reset).

`--ui` opens and activates one separate native Test Results window listing
pending/running/passed/failed cases, durations and failure messages.
It follows the imported Comet test-runner design: a summary toolbar, tests
grouped by source file on the left, numbered steps and duration bars in the
middle, and action arguments, expected/received failures and evidence on the
right. List rows fill their columns; long titles and step descriptions stay
on one line and truncate with an ellipsis, keeping status and durations visible.
The pass/fail counts sit beside the suite title: passed text is muted with a
green dot; failures use danger text and a danger dot (faint text and a neutral
dot when there are no failures).
Tests are indented beneath their source files. Step rows have a fixed,
right-aligned number gutter before the status icon and action text.
The filter matches test names and source paths; Cmd-F / Ctrl-F focuses
it. Click a list to focus
navigation: up/down selects steps and left/right selects tests. Snapshot/Tree
switches between the saved app image and retained JSON (tree previews are
limited to 256 KiB; full files remain in the artifacts). Screenshots mark the
target element when its test ID and saved bounds are available. `Run all`
starts a new run; `Rerun failed` executes only failed cases and preserves the
last results of passed cases. These buttons are unavailable while running.
Click a test to see its steps, then click a step to see its
action, status, duration, errors and screenshot. A failing step is selected by
default. With `--ui`, every executed step captures a screenshot immediately
after its action or assertion; skipped steps have no screenshot. This does
not wait for arbitrary asynchronous work—use an assertion to wait for the
state you want to capture. Screenshots are saved in the case artifact directory
and linked from both the native viewer and HTML reports. Capture failures fail
the step and appear as artifact errors. Each captured image also records a tree;
missing tree artifacts are reported without hiding the test result. Without `--ui`, capture remains limited
to failed steps and explicit `screenshot` actions. The results window survives
interpreter resets and is excluded from application trees, window selectors,
picking and screenshots. Close this window to exit the runner after reviewing
the results; without `--ui`, the command exits automatically for CI. A single
scenario also accepts `--ui`, producing a one-case suite report. The results
window is brought to the foreground only when first created, not on progress
updates or interpreter resets. Add `--background` alongside `--ui` to keep the
viewer non-activating too; `--background` without `--ui` is rejected because
test apps already launch without activation. The application under test still launches in
the background. The viewer has its own native process, shared across the entire
directory run. App startup failures and crashes therefore leave the viewer
available; closing it ends the runner. No viewer process is launched without
`--ui`.

Test-runner layout defaults are on `Theme.metrics` / `GpuixMetrics`:
`testToolbarHeight: 40`, `testSectionHeight: 28`, `testRowHeight: 28`,
`testStepHeight: 30`, `testFooterHeight: 22`, `testTestsWidth: 264`,
`testStepsWidth: 360`, `testArgumentWidth: 72`, `testWindowWidth: 1240`,
`testWindowHeight: 780`, `testPadding: 14`, `testDurationWidth: 44`,
`testDurationBarWidth: 40`, `testStatusDotSize: 6`, `testFilePadding: 10`,
`testCaseIndent: 16`, `testStepPadding: 12`, and `testStepNumberWidth: 16`.
The standalone viewer uses the default theme.

The authenticated development RPC additionally accepts `{ "method": "reset" }`
and returns `{ "windows": [...], "durationMs": ... }` after a full interpreter
reset and paint. `{ "method": "testReport", "name": "Suite", "cases": [...] }`
creates or updates the native results window. Case updates contain `index`
(0–9999), `name`, `status` (`pending`, `running`, `passed`, `failed`, `skipped`),
optional `durationMs`, `suite` (source group), nullable `error`, and optional `reportPath`: an absolute
path to the case's `report.json`, loaded by the native host for step evidence.
Reports are limited to 16 MiB and 10000 steps; screenshot and tree paths must be filenames
within the report directory. Screenshot files must remain available while reviewing.
Send at most 32 updates per call;
names are limited to 1024 bytes and errors to 4096 bytes. These debugging APIs
are available only when the authenticated development server is enabled.
`{ "method": "testCommands" }` drains the viewer's queued `"all"` / `"failed"`
rerun requests; the runner polls it after a run completes.
`{ "method": "testRun", "failedOnly": false }` queues the same request as
Run all; set `failedOnly: true` for Rerun failed. It rejects requests while
tests are pending/running or another run is queued, and failed-only requests
when nothing failed. These control calls target the viewer's own authenticated
endpoint (its logs are in the output's `viewer/` directory), not an app under test.
Step reports may
include `snapshot` metadata (image `width`, `height`, `scaleFactor`, target
`testId` and bounds, and expected/received assertion values) for the evidence
viewer. Screenshot, tree and bounds collection do not freeze asynchronous app
updates; use explicit assertions when a settled state is required.

#### Measuring interpreter reset costs

`gpx bench-reset APP [--iterations COUNT]` (default 20, range 1–1000) is a
measurement harness, not a scenario reset API. It creates one non-activating
native window, then repeatedly destroys the interpreter, loads the entry into
a fresh interpreter, reconstructs its retained tree, replaces the GPUI root,
and builds a fresh frame in that same window. JSON output separates runtime
load/evaluation, Lua mount, old-runtime disposal, root replacement, and CPU
layout/paint scene construction. JavaScript's load measurement includes its
initial reconciler commit. Native window/device/font initialization is retained
across iterations. Source and framework modules are reloaded, not snapshotted.

For several fresh launches and median/p95 statistics, run
`bun scripts/bench-reset.ts examples/solid-counter.luax examples/counter.tsx`.
`LAUNCHES` (default 5), `ITERATIONS` (default 20), and `GPX` (release binary
path) configure the driver. It measures external process launch to first scene
construction via a stderr marker and writes raw samples to
`packages/react/screenshots/reset-bench/results.json`.

Only the first initially open window is measured. This harness does not attach
the app's normal event/HTTP/tray loop or wait for asynchronous application
work, image downloads, GPU completion or display presentation. Immediate
JavaScript startup timers run as in the normal launcher. This estimates the
cost of a full interpreter/tree reset with warm native resources; it does not
yet implement complete test-suite isolation or measure end-to-end assertions.
See [measured results and methodology](docs/reset-benchmark.md) for the current
Lua counter/workspace and embedded React measurements.

#### Running scenarios

`gpx test scenario.json` launches an embedded Lua/LuaX or JavaScript/TypeScript
app in the background, runs ordered steps through the existing debug API, and
exits with status 0 for success or 1 for failure. It needs no Bun/Node launcher
or additional test service. Windows still render normally: this is a
non-activating desktop test, not a headless renderer. Use a release `gpx`
build, with `test-support` enabled for screenshots (the default).

```sh
gpx test examples/scenarios/counter.json
gpx test examples/scenarios/counter.json --output test-results/counter
```

```json
{
  "schemaVersion": 1,
  "name": "Increment counter",
  "app": "../solid-counter.luax",
  "timeoutMs": 5000,
  "steps": [
    { "action": "expectText", "testId": "solid-counter", "text": "Count: 0" },
    { "action": "click", "testId": "solid-counter" },
    { "action": "expectText", "testId": "solid-counter", "text": "Count: 1" },
    { "action": "screenshot", "name": "Updated counter" }
  ]
}
```

`schemaVersion` must be 1. Unknown fields and action names are rejected.
`app` is an entry file resolved relative to the scenario JSON in source mode. Each invocation starts
one fresh process (reused between suite cases) and closes it afterward, including
after failures, or when the results window is closed with `--ui`. The first
open window is selected initially. The runner generates its own random debug
token and never includes it in reports. The app's usual external side effects
are real; scenarios do not sandbox the app or mock network requests.

Supported actions:

| Action | Fields and behavior |
| --- | --- |
| `click` | `testId`: waits for exactly one enabled node with positive painted bounds, then clicks its center once |
| `press` | `keys`: native key sequence, e.g. `tab enter` or `cmd-a`; targets the selected window's current focus |
| `expectText` | `testId`, `text`, optional `exact` (default false): concatenated retained descendant text must contain/match the expected string |
| `expectVisible` | `testId`: exactly one mounted node must have positive painted bounds; does not prove it is unobscured |
| `expectAbsent` | `testId`: no matching node may remain mounted |
| `expectProp` | `testId`, `prop`, `value`: exact JSON equality against a retained custom prop, e.g. input `value`; not computed styles |
| `window` | `index`: select a zero-based entry in the debug API's current open-window list, waiting for it to exist |
| `screenshot` | Capture the selected window; optional `name` labels the report step |

Every step accepts an optional `name` and `timeoutMs`. The default timeout
is 5000 ms, configurable at scenario level; values must be 1–300000 ms.
Initial process startup is allowed at least 10 seconds, separately from step deadlines.
Assertions and click prerequisites retry every 50 ms until their deadline.
`press` emits a key-down/key-up pair for each key, allowing controls that
activate on key release to work while preserving GPUI's text-input handling.
Clicks and key sequences are sent only once, never replayed on assertion
failure. Duplicate test IDs are errors, not first-match selectors. Assertions
inspect retained host nodes rather than framework component functions or
native inspector chrome. Text produced internally by native markdown/code
elements is not retained descendant text. This first runner does not provide
arbitrary evaluation, text filling, dragging, scrolling or image comparison.

The runner stops the current case at the first failed step and marks its later steps
skipped. It writes `report.json` and an offline-viewable `report.html` linking
local screenshots, plus `app.stdout.log` and `app.stderr.log`. Failure artifacts
include a screenshot and a detailed retained tree when the app is still
reachable; capture failures are reported without hiding the original error.
An explicit screenshot step fails if capture fails. Setup failures are recorded
in the report too. Invalid scenario files are rejected before launch.

By default results go into a unique `test-results/run-...` (single scenario) or
`test-results/suite-...` directory relative
to the command's working directory. `--output DIRECTORY` selects an explicit
location and replaces its reports/logs. Screenshots use step-number filenames.
Reports, logs and trees may contain application data and credentials; treat
these local artifacts accordingly. In CI, use a runner with the desktop/GPU
environment GPUI normally needs and upload the results directory even on failure.

### Embedded development API

`gpx --dev-server PORT app.luax` (also `.tsx`, `.lua`, and the other supported
entry extensions) starts a native HTTP testing API and enables `--watch`.
It needs no JavaScript launcher for Lua apps. Bindings are IPv4 loopback only;
port `0` chooses a free port, printed on stderr. Set `GPUIX_DEV_TOKEN` to a
random secret of at least 32 ASCII letters/digits before starting:

```sh
export GPUIX_DEV_TOKEN="$(openssl rand -hex 32)"
packages/native/target/release/gpx --dev-server 4318 examples/solid-workspace/main.luax
curl http://127.0.0.1:4318/rpc \
  -H "Authorization: Bearer $GPUIX_DEV_TOKEN" \
  -H 'Content-Type: application/json' -d '{"method":"windows"}'
```

Send JSON with `POST /rpc`. Responses contain either `{"result": ...}` or
`{"error": "message"}`; inspect the body even for HTTP 200. Supported commands:

| Request | Result |
| --- | --- |
| `{"method":"health"}` | `{ready, pid}`; ready means a GPUIX window exists |
| `{"method":"windows"}` | Array of native numeric window IDs (including Lua secondary windows) |
| `{"method":"tree","window":ID}` | Retained automation tree, including `testId` and text |
| `{"method":"tree","window":ID,"details":true}` | Host tree with styles, event names and custom props |
| `{"method":"subtree","window":ID,"nodeId":NODE}` | Selected subtree as `{nodeId, revision, unchanged, tree}` |
| `{"method":"screenshot","window":ID}` | PNG as `{mimeType, encoding: "base64", data, width, height, scaleFactor}` |
| `{"method":"geometry","window":ID}` | Last painted host border boxes, keyed by node ID, in window-local logical pixels |
| `{"method":"pick","window":ID,"x":40,"y":80}` | `{nodeId: NODE_OR_NULL}`; last-painted mounted host at that point |
| `{"method":"highlight","window":ID,"nodeId":NODE}` | Draw a temporary native outline; `nodeId: null` clears it |
| `{"method":"click","window":ID,"x":40,"y":80}` | Dispatch a left click in window-local logical pixels |
| `{"method":"click","window":ID,"x":40,"y":80,"button":2}` | Right click; `button` is 0 = left (default), 1 = middle, 2 = right |
| `{"method":"press","window":ID,"keys":"tab space"}` | Dispatch space-separated GPUI keystrokes, e.g. `cmd-a` |

After the initial `tree` call, pass any returned node's `id` as `nodeId` to
`subtree`. Alternatively, use `testId: "section-name"` (must match exactly one
mounted node). Provide only one selector; omitting both selects the window root.
`details: true` includes styles, events and custom props, just as on `tree`.
The response includes an opaque string `revision`. Poll the same selection with
`ifRevision: "previous-token"`: unchanged responses contain only `nodeId`,
`revision`, and `unchanged: true`, without serializing its descendants.
Polling by `nodeId` also avoids walking those descendants.
Changes outside the selected section do not invalidate its token. A change
inside returns `unchanged: false` and a fresh **whole selected subtree**, not a
mutation diff. Node-ID selection checks only the ancestor chain; `testId`
selection searches the mounted tree, so retain `nodeId` for frequent polling.
Missing, removed, detached or ambiguous selections return an error. Tokens
distinguish tree replacements and detail modes; after reload, prefer `testId`
to re-resolve nodes whose IDs may have changed. Revisions describe retained host
state, not paint/scroll/animation changes or inherited appearance from ancestors;
use screenshots for visual assertions. The original `tree` response is unchanged.

Input uses GPUI's native dispatch, not direct script callbacks. Input responses
acknowledge dispatch, **not** completed script work or paint; poll `tree` for the
expected state. Window IDs remain valid only while that native window is open.
The exported tree is the **retained host-element tree**, not React/Lua component
functions or Solid owners. Tree responses omit painted bounds because geometry
changes independently of retained-tree revisions. `geometry` reads a separate,
window-scoped paint registry; unpainted, hidden and virtualized-offscreen nodes
have no entry. Boxes describe the most recent paint, not a layout/paint barrier.
`pick` considers painted boxes clipped by GPUI's current content mask, in reverse
paint order, and ignores detached nodes. It is an inspection aid, not GPUI's
interactive hit-test: non-interactive text and images can be picked, and native
widget internals remain one host node. Highlights use the visible clipped box,
do not change layout or intercept input, and expire after two seconds even if
the inspector disconnects. Closing a view releases its bounds.
Screenshots target that native window and
capture its GPUI content from a freshly drawn frame, without desktop capture,
window activation, or server-side file writes. Decode `result.data` as base64 to
save a PNG on the client; dimensions are physical pixels, with `scaleFactor`
relating them to logical click coordinates. Captures over 16 megapixels are
rejected. Screenshots require the `test-support` build feature (enabled by
default) and a backend supporting GPUI image readback; failures return `error`.
Capturing a frame is not a barrier for arbitrary pending application work: poll
the tree for the expected state before taking an assertion screenshot.
The API does not expose locators, arbitrary evaluation, filesystem access, or
the full JS automation protocol below.
Source edits use the normal watcher/hot-refresh behavior. `--check` cannot be
combined with `--dev-server`. Closing the app ends the server.

Foreign browser-origin requests and transfer-encoded bodies are rejected. The
exact server origin is accepted for the bundled inspector; all RPCs still need
the bearer token. Host headers must match the printed `127.0.0.1:PORT` address
(use that address, not `localhost`), preventing DNS-rebinding access. Requests are
handled serially, with an 8 KiB JSON limit, a 16 KiB total read limit, socket
timeouts, and a five-second app-response timeout. Accepted connections use
blocking reads with timeouts, so headers and JSON may arrive in separate packets.
Keep the token private; this
is an opt-in local development interface, not a public application service.

#### In-app inspector

Run an embedded Lua/LuaX or QuickJS app with `--watch` (`just start` and
`just start-solid` already do this). **Right-click an application element →
Inspect element** opens a native inspector dock at the bottom of that window,
selects the clicked host node, and expands its ancestors. No browser, HTTP
server, token or JavaScript launcher is required. `--dev-server` also enables it.
Normal launches without either development option do not install these controls.
Development-mode right clicks over application elements are reserved for this
inspection menu. Click outside the menu or press Escape to dismiss it.

The dock reads the same Rust-owned retained tree directly. It shows a
virtualized expandable host tree and the selected node's declared styles,
custom props, event names and last-painted border box. The application lays out
above the dock; opening or closing it does not remount components or change
their state. Each native window has its own inspector selection and expansion
state, even when the application shares a store across windows.

The cursor icon at the left of the toolbar lets you click the running application
to inspect another node without activating it; click it again or press Escape to cancel.
The Elements tab sits beside it, and the close icon sits at the far right.
Inspector chrome and its context menu are excluded from picking, including API
point queries; they never select application elements underneath them.
The selected painted element has a non-interactive outline while the dock is
open. The close icon restores the application area. Toggle the dock with
`cmd-alt-i` on macOS or `ctrl-shift-i` on Windows/Linux. Selecting a node reveals
and scrolls to its tree row. Removed selections are cleared; host IDs and
expansion state are not guaranteed to survive hot reload.

Inspector layout follows `theme.metrics`, using these optional overrides:

| Metric | Default | Meaning |
| --- | --- | --- |
| `inspectorHeight` | 280 | Dock height in logical pixels, capped at half the window height |
| `inspectorRowHeight` | 22 | Tree row height |
| `inspectorTextSize` | 12 | Inspector text size |
| `inspectorPadding` | 8 | Panel/header/menu padding |
| `inspectorIndent` | 14 | Tree indentation per depth |
| `inspectorIconSize` | 14 | Toolbar and element-type icon size |

#### Network tab

The native inspector's **Network** tab records requests made through GPUI's
shared HTTP client in development launches (`--watch` or `--dev-server`). This
includes Lua's `gpuix.fetch`, embedded JavaScript's global `fetch`, and native
HTTP(S) images. It does **not** intercept
Bun/Node `fetch`, third-party Lua networking, subprocess traffic, or every
connection made by the application. Loading embedded JavaScript modules from
disk does not create network requests. Production launches do not install the
recorder.

The toolbar pauses/resumes recording of new requests, clears history, filters
by URL/method/status (up to 256 filter characters), and selects All/Fetch/JS/CSS/Img categories. Categories
come from the response content type, with unknown/pending requests in Fetch.
The table shows status, method, URL, consumed response bytes, elapsed time and
a relative waterfall. Select a row for **Headers**, **Payload**, **Response**
or **Timing**. HTTP error responses remain normal responses; transport errors,
cancelled requests and bodies dropped before EOF are marked separately.
Timing reports observed headers/body/total durations, not DNS/TLS phases or
per-redirect timings. Body duration includes time the consumer spends reading.

Recording is application-wide, while tab/filter/selection state belongs to each
window. Requests made before opening the dock are included. Pausing skips new
requests but lets existing records finish. Clearing removes even pending records;
their later completion does not put them back. History is bounded to 256 requests,
with at most 16 KiB each of request/response headers and body previews per request.
The recorder observes streams; it does not eagerly buffer them or change callbacks.

Requests are not redacted: URLs (including queries), headers (including
authorization, cookies, redirect locations and referrers), and body previews
show the captured values. Valid complete JSON is pretty-printed; forms,
invalid/truncated JSON and untyped UTF-8 bodies are shown as text. Non-UTF-8
binary bodies show their byte count instead. Existing capture limits still
apply, including a 2,048-character URL limit. This is a local development tool:
screenshots can contain credentials and other sensitive data. Nothing is persisted.

Network layout also accepts `theme.metrics` overrides: `inspectorNetworkColumns`
is `[status, method, size, time, waterfall]` (defaults `[36, 44, 44, 44, 56]`);
Name takes the remaining width. Other defaults are `inspectorNetworkToolbarHeight: 28`,
`inspectorNetworkFilterWidth: 96`, `inspectorNetworkDetailLabelWidth: 84`,
`inspectorNetworkTextSize: 11`, `inspectorNetworkListFraction: 0.63` (clamped to
0.2–0.8), and `inspectorNetworkDetailRowHeight: 19`.

The Elements tab is a read-only **host-element** inspector, not a framework component/hook
debugger. Native widget internals remain one host node. It does not edit
styles/state, resolve source locations, or profile rendering. Inspector chrome
is outside the application's retained tree and cannot inspect itself.
Standalone Bun/Node applications do not yet have a development-inspector option.

#### Optional external inspector

Open the printed `http://127.0.0.1:PORT/inspector` URL in a browser and enter
`GPUIX_DEV_TOKEN`. The inspector is bundled into `gpx`: no separate frontend
build or server is needed. The token stays in page memory, not local storage or
the URL; Disconnect clears it. The unauthenticated HTML page contains no app
data or credentials.

Select a native window to browse its expandable host-element tree and inspect
declared styles, custom props, event names and last-painted border-box geometry.
The tree uses revision-checked polling every 750 ms; geometry is fetched
independently so scrolling need not invalidate the tree. Selecting an element
temporarily outlines it in the running app. **Refresh screenshot** captures a
preview; enable **Pick from preview** and click it to select an element without
sending an application click. The preview is manual, not a live video stream;
refresh after app changes, because picking uses the current native paint state.
Window discovery follows opened and closed windows. Removed selections are
cleared; IDs and expansion state are not guaranteed to survive hot reload.

The external companion has the same read-only host-tree limitations. It works
with embedded Lua/LuaX and QuickJS apps using `--dev-server`, not standalone
Bun/Node apps. The native dock above is the primary in-app debugging UI.

### JavaScript automation client

Mark elements with **`testId`**, then drive them like Playwright. The same
client works in vitest, inside browser pages, and against a child process.
Mouse actions use the normal GPUI input path in all three hosts.

```tsx
<div testId="sidebar-collapse" onClick={onCollapse}>‹</div>
<textarea testId="composer" value={draft} onChange={...} />
<div testId="send" onClick={onSend}>↑</div>
```

```ts
import { createTestRoot } from '@gpuix/react'
import { connectTest } from '@gpuix/react/automation'
import { ChatApp } from './chat'

const { render, renderer } = createTestRoot()
render(<ChatApp />)
const app = await connectTest(renderer)

await app.screenshot({ path: 'open.png' })

await app.clock.pause()
await app.getByTestId('sidebar-collapse').click()
await app.clock.fastForward(200)
await app.screenshot({ path: 'collapsed.png' })

await app.getByTestId('composer').fill('hello gpuix')
await app.getByTestId('send').click()
await app.screenshot({ path: 'sent.png' })
```

That is the chat example. The real test lives in
[`examples/chat.test.tsx`](https://github.com/remorses/gpuix/blob/main/examples/chat.test.tsx).

```
createTestRoot()          browser render()          launch({ command, args })
       │                         │                              │
       ▼                         ▼                              ▼
connectTest(renderer)      globalThis.gpuix                child stdin / stdout
       │                         │                              │
       └─────────────────────────┴──► App / Locator ◄───────────┘
                                  click, fill, query, clock
```

### Browser apps

Every browser render installs the automation `App` as **`globalThis.gpuix`**.
It is always available after `render()` returns. No setup flag or separate
transport is required.

```ts
await page.evaluate(async () => {
  await globalThis.gpuix
    .getByTestId('sidebar-collapse')
    .click()

  await globalThis.gpuix
    .getByTestId('composer')
    .fill('hello from Playwriter')

  await globalThis.gpuix.clock.pause()
  await globalThis.gpuix.clock.fastForward(200)
})
```

The browser global supports locators, input, tree and text queries, bounds,
selection, scrolling, focus, and clock control. Browser pages cannot write an
arbitrary local screenshot path. Use the controlling browser tool for that:

```ts
await page.screenshot({ path: 'review/chat.png', scale: 'css' })
```

Bounds come back in **canvas pixels**, not CSS pixels, because that is the
coordinate space GPUI lays out in. On a 2x display a locator at `x: 44` sits at
CSS `x: 22`. Convert before handing a rectangle to a browser tool:

```ts
const scale = await page.evaluate(() => {
  const canvas = document.querySelector('canvas')!
  return canvas.width / canvas.clientWidth
})
const { bounds } = await page.evaluate(() =>
  globalThis.gpuix.getByText('New Task').waitFor(),
)
await page.screenshot({
  scale: 'css',
  clip: {
    x: bounds.x / scale,
    y: bounds.y / scale,
    width: bounds.width / scale,
    height: bounds.height / scale,
  },
})
```

Do not read `window.devicePixelRatio` for this. An automation tool can override
the viewport scale factor after GPUI has already sized its canvas, and then the
two disagree.

### Locators

| Call | Matches |
|---|---|
| `app.getByTestId('send')` | The `testId` prop |
| `app.getByText('New chat')` | A node's own text |
| `app.getByType('textarea')` | The host element type |
| `locator.getByText('...')` | A descendant of another locator |

`click()` hits the center of the last painted bounds. `fill(text)` replaces the
focused editor contents. `press('enter')` sends one key. `waitFor()` polls until
exactly one match exists. `textContent()` returns the node's own text plus every
descendant's, like DOM `textContent`.

### Mouse, wheel, and drag

| Call | What it does |
|---|---|
| `locator.hover()` | Moves the pointer to the center, so hover styles and tooltips fire |
| `locator.wheel(dx, dy)` | One wheel event over the center |
| `locator.dragBy(dx, dy)` | Presses on the center, travels, releases |
| `locator.dragTo(target)` | Same, ending on another locator or a `{ x, y }` point |
| `app.mouse.move / down / up / click` | Raw pointer input in window coordinates |
| `app.mouse.wheel(target, dx, dy)` | A wheel over a point or a locator |
| `app.mouse.drag(from, to)` | A drag between two points, two locators, or a mix |

A drag sends **interpolated moves**, not one jump, because snapping, live
previews, and per-move commits only appear when the pointer travels. Pass
`steps` to control how many, and `offset` to press away from the center.

```ts
await app.getByTestId('clip-7').dragBy(120, 0, { steps: 6 })
await app.getByTestId('clip-7-trim-end').dragTo(app.getByTestId('clip-8'))
await app.mouse.drag({ x: 240, y: 500 }, { x: 700, y: 620 })
```

Every mouse call takes **`modifiers`** in the same syntax as `press('cmd-a')`,
so cmd-wheel zoom, shift-click range selection, and alt-drag duplication are all
testable:

```ts
await app.getByTestId('canvas').wheel(0, 120, { modifiers: 'cmd' })
await app.getByTestId('clip-8').click({ modifiers: 'shift' })
```

`click()` needs painted bounds. **Every element that accepts `testId` records
them**, including `<img>`, `<svg>` and `<anchored>`. An `<anchored>` reports the
box of the overlay itself, not of the trigger it is anchored to, so `click()`
lands on the menu even when it is deferred and snapped back inside the window.

`<virtual-list>` is the exception, and it takes no `testId`. gpui's list is not
an interactive element, so it has nothing to record a box against. Put the
locator on a wrapping `<div>`.

### Screenshots and clock

`app.screenshot({ path })` writes the current GPU frame as a PNG.

`app.clock.pause()`, `set(ms)`, and `fastForward(ms)` freeze native motion time.
Use that to capture a sidebar animation at known timestamps:

```ts
const startedAt = await app.clock.pause()
await app.getByTestId('sidebar-collapse').click()
await app.captureFrames('review/sidebar', [
  startedAt,
  startedAt + 100,
  startedAt + 200,
])
```

### Live apps

`launch({ command, args })` starts the app and speaks the same commands
over stdin as SSE `data:` lines. The app listens only when stdin is a **pipe**,
so a normal terminal run is unchanged. Lines without a `data:` prefix are
ignored; `console.log` cannot break a message.

```ts
import { launch } from '@gpuix/react/automation'

const app = await launch({
  command: 'bun',
  args: ['examples/chat.tsx'],
  env: { GPUIX_BACKGROUND: '1' },
})
await app.getByTestId('composer').fill('hello')
await app.getByTestId('composer').press('enter')
await app.getByText('hello').waitFor()
await app.screenshot({ path: 'live.png' })
await app.close()
```

Every live-app check must set `GPUIX_BACKGROUND=1`, and the app entry must map
that flag to `focus: false`. On macOS and Windows, automation uses the real
window input and paint pipelines without making the window active, so taking
the user's keyboard has no test benefit. Linux currently ignores `focus`.

`fill()` and `press()` dispatch through the live GPUI window input pipeline, so
native `<input>` and `<textarea>` elements receive GPUI's keyboard and IME
handling instead of a test-only input path.

## Testing

Run `cd examples && bun run typecheck` to check the top-level React examples,
including their test and performance fixtures. CI runs this check alongside
the example-app typecheck; Bun does not typecheck applications when running them.

The locators above sit on a **GPU-backed test renderer** (`TestGpuixRenderer`).
It runs the same `GpuixView`, `build_element()`, `apply_styles()`, and event
handlers as production. Test windows are positioned offscreen and rendered by
Metal on macOS or DirectX on Windows. On Linux there is no window at all: the
frame renders headless through WGPU, so tests need no compositor. The methods
below are the lower-level API when a locator is not enough.

| Platform | Test renderer | PNG capture |
|---|---|---|
| macOS | Metal | Yes |
| Windows | DirectX | Yes |
| Linux | WGPU, headless | Yes |

```ts
import { createTestRoot } from '@gpuix/react/testing'

const { root, renderer } = createTestRoot()

root.render(<MyComponent />)
renderer.flush()  // triggers GpuixView::render() on the native GPU

// Simulate events through GPUI's native input pipeline
renderer.nativeSimulateClick(50, 50)
renderer.nativeSimulateKeystrokes('enter')

// Inspect results
const events = renderer.drainNativeEvents()
renderer.captureScreenshot('/tmp/test.png')
const text = renderer.getAllText()
```

### Testing native elements

`getAllText()` only sees `<text>` nodes in the retained tree. `<code>`, `<diff>`
and `<markdown>` paint their text inside GPUI, so use `getPaintedText()`, which
returns every string painted in the last frame in paint order:

```ts
root.render(<code code={'a\nb'} language="ts" />)
expect(renderer.getPaintedText()).toEqual(['a', 'b'])
```

Selection has its own helper. Listeners are registered during **paint**, so
`dragSelect` flushes between every step; calling `simulateMouseDown` / `Move` /
`Up` by hand without those flushes selects nothing:

```ts
expect(renderer.dragSelect(20, 30, 900, 300)).toBe('first line\nsecond line')
```

A highlight is a **quad**, so no amount of `getPaintedText()` will show it. Use
`getPaintedHighlights()`, which reports the matched range in UTF-16 units plus
the boxes it actually drew, one per visual row:

```ts
root.render(
  <div highlight={{ query: 'quick' }}>
    <text>the quick brown fox</text>
  </div>,
)
const [hit] = renderer.getPaintedHighlights()
expect(hit.text.slice(hit.start, hit.end)).toBe('quick')
expect(hit.rects).toHaveLength(1)
```

### Testing an app under `gpx`

`loadJs` runs an app's entry in the test window the way `gpx` runs it, in
the embedded QuickJS runtime rather than in the test process. The window's
events go to that app, and `runJsTimers()` runs its timers that are due,
returning the milliseconds until the next one. It needs a `.node` file
built with the `quickjs` feature, which published packages don't include:

```sh
(cd packages/native && bun run build:quickjs)
```

```ts
import { hasQuickJsTestRenderer, TestRenderer } from '@gpuix/native/testing'

const renderer = new TestRenderer({ width: 480, height: 360 })
renderer.loadJs('/path/to/main.tsx') // calls render() from @gpuix/react
renderer.nativeSimulateClick(50, 50)
while (renderer.runJsTimers() === 0) {}
renderer.flush()
```

`packages/react/src/__tests__/quickjs-parity.test.tsx` uses it to run each
app in `fixtures/parity` under both Node and `gpx`, and to check they leave
the same tree. Without a `quickjs` build those tests skip.

### Assert numbers, not pixels

For a stateful surface, paint the state you want to assert into a **readout**
element and read it with `textContent()`. A screenshot tells you that something
changed; a readout tells you what, and the failure message names the number.

```tsx
<text testId="readout">{`x=${scrollX} y=${scrollY} zoom=${zoom} sel=${selected}`}</text>
```

```ts
const readout = await app.getByTestId('readout').textContent()
expect(readout).toBe('x=140 y=60 zoom=24 sel=clip-7')
```

Every test in [`examples/timeline.test.tsx`](./examples/timeline.test.tsx) works
this way, including the drag, trim, snap, and zoom gestures. Keep the screenshot
as well, for a human to look at after the run.

Screenshots land in `packages/react/screenshots/` and `examples/screenshots/`,
both gitignored, so they can be inspected after a run without adding a binary
diff to every commit. The curated set the README links to lives in
`docs/images/` and is regenerated with:

```bash
bun scripts/screenshots.ts
```

## Developing the Rust side

JS remount is covered above. There is **no hot reload for the native half**,
and there cannot be: `require()` of a `.node` file calls `process.dlopen`, Node
has no matching unload, and the live state (GPUI's platform, GPU device, open
window, UI thread, and selection registry) stays inside the loaded library. A
second load would create independent native state while the first library
remains loaded.

The rebuild is fast enough that it does not matter. Measured on an M-series Mac
after touching one file:

| Step | Time |
|---|---|
| `cargo check --lib` | 1.5s |
| `cargo build --lib` | 4.9s |
| `bun run build:debug` (napi) | ~2s |
| One vitest screenshot file | ~2s |

`bun run dev` wires that into a loop: it watches `packages/native/src`,
rebuilds, and re-renders the screenshot tests. **Rust edit to fresh PNGs is
about 4 seconds.**

```bash
bun run dev                      # rebuild, re-render the showcase screenshots
bun scripts/dev.ts --shots diff  # only tests matching "diff"
bun scripts/dev.ts --app native-text   # rebuild, restart an example app
```

Screenshot mode is the better default. Open
`packages/react/screenshots/showcase.png` in Preview.app, which reloads on
write, and unlike a live window the PNG can also be read by an agent.

Two things avoid the rebuild entirely:

- **Content** already lives in props. Change `patch` or `source` and the next
  frame shows it.
- **Design numbers** live in `theme.metrics`. Tuning a row height or heading
  scale is a React re-render.

The test renderer uses `VisualTestAppContext` with a `TestDispatcher` for deterministic scheduling. Event simulation goes through GPUI's coordinate-based hit testing and dispatch — not synthetic JS events.

## Experimental embedded JavaScript runtime

### Error locations

Embedded React and Solid errors map compiled TypeScript/JSX lines and columns
back to the source files. Hot updates keep plain, editor-clickable filenames
in stacks and `Error.prepareStackTrace` call sites, without internal `?hot=N`
suffixes. Missing-export diagnostics retain complete module paths and export
names, including long ones. Each loaded version keeps its own source map until
the interpreter is disposed, because older callbacks can still execute.

Solid applications running under Bun still have a source-location limitation:
Bun 1.4.0 ignores compiler source maps returned through its runtime plugin,
so errors can refer to generated lines. This does not affect the embedded
`gpx` runtime. See [Bun's plugin source-map issue](https://github.com/oven-sh/bun/issues/6173).

### HTTP requests

Embedded JavaScript provides a promise-based global `fetch` using the same
native HTTP/TLS client as Lua and GPUI images. It works with React and Solid;
development requests appear in the native inspector's Network tab. Try
`gpx --watch examples/fetch.tsx`, then click **Look up public IPv4**.
The same example runs under Bun/Node using that runtime's own fetch, but those
requests are not captured by the native inspector.

```ts
const response = await fetch("https://api.ipify.org?format=json")
if (!response.ok) throw new Error(`HTTP ${response.status}`)
const { ip } = await response.json()
```

This is a buffered subset of the browser API, not a complete Web Fetch
implementation. URLs must be absolute HTTP(S) strings without credentials.
Options are `method`, `headers` (object, entry pairs or `Headers`), `body`
(UTF-8 string only), `signal` (`AbortController` / `AbortSignal`), and
`timeoutMs` (default 30000, range 1–300000, covering headers and body).
Unknown options reject rather than silently doing nothing. GET/HEAD cannot
have a body. Requests and responses are limited to 8 MiB, with at most 64
pending requests. Redirects are returned, not followed; HTTP errors resolve
normally, transport failures reject with `TypeError`, and aborts reject with
the signal's reason (`AbortError` by default). Runtime disposal cancels pending
requests; component cleanup should abort its own requests.
Render the initial window before awaiting a request: queued HTTP work starts
in the application's native event loop, not during module startup validation.

Responses provide `status`, `ok`, `url`, `redirected` (false), `headers`,
`bodyUsed`, and asynchronous `text()`, `json()`, and `arrayBuffer()` methods.
The body can be consumed only once. Text is decoded as UTF-8 with replacement
for invalid bytes. There are no streaming bodies, `Request`/`Response`
constructors, multipart forms, cookie jar, browser cache, CORS enforcement or
browser credentials handling. `Headers` supports iteration and the usual
get/has/set/append/delete/forEach operations. Abort signals support `aborted`,
`reason`, `throwIfAborted`, abort listeners, `onabort`, and `AbortSignal.abort`;
they are not full DOM EventTargets. `--check` validates and queues requests
without executing them, just like the Lua path.

### Running embedded apps

`gpx` runs a React or Solid app without Node or Bun. It compiles TypeScript
and React JSX with oxc, and Solid JSX with Solid's Rust compiler, then runs
the app in an embedded QuickJS engine and draws it with
GPUI, all in one process:

```bash
(cd packages/native && bun run build:embedded)
cargo run --release --manifest-path packages/native/Cargo.toml \
  --features quickjs --bin gpx -- app.tsx
```

The entry file's extension picks the engine: `.tsx`, `.ts`, `.mts`, `.jsx`,
`.js` and `.mjs` run in QuickJS, `.lua` and `.luax` in the Lua runtime below.
`--check` loads the app without opening a window. The window uses the options
the app passes to `render()`; `--title`, `--width` and `--height` beat them.
Without a title, the window is named after the entry file.

`--watch` tracks the entry and imported JavaScript/TypeScript modules, text
imports (`with { type: "text" }`), and the TypeScript/JavaScript configs
consulted for JSX compilation, including extended configs. Imports outside
the entry directory are included. Dynamically imported modules join the watch
set when loaded; missing import candidates encountered during a failed update
are watched for creation. There is no recursive scan of unrelated source files. Changes are
content-polled every 100 ms and delivered after a stable poll.
Watch mode runs the frameworks' development builds, with their warnings and
checks. A React app gets Fast Refresh, as under Vite: a
changed file that exports only components runs again and React
swaps them in place, keeping their state, unless their hooks changed. A
changed file that exports anything else also runs again in the files that
import it, up to files that export only components. A file that fails to
compile or throws is reported, and the app runs on as it was; the next
update brings in the rest of that one's changes. Solid apps use Solid 2's
refresh transform and runtime: an edited component remounts when its signature
or dependencies change, while unaffected parents and siblings retain their
signals. Changes to ordinary imported modules propagate to the nearest
self-accepting component modules. Syntax errors are checked before disposal,
so a failed compile leaves the mounted UI intact and the next edit can recover.
When a change reaches the entry file, or a hot module invalidates the update,
the app starts again in the same window with its state reset. A changed
config automatically restarts the interpreter and resets state so JSX settings
are re-read. This includes creating a nearer `tsconfig.json`/`jsconfig.json` or
editing a consulted extended config. An invalid config leaves the current app
running; fixing it triggers another restart attempt. Neither framework
hot-reloads in production mode. Lua's directory-based watcher is unchanged.

Development app modules receive `import.meta.hot` with persistent per-module
`data`, `accept(callback?)` for self-acceptance, `dispose(callback)`, `decline()`
and `invalidate()`. Disposal callbacks receive `data` before replacement code
runs. Declining a module propagates the update to its importers; invalidating
an update requests a restart. Dependency-list forms of `accept` are not supported.
Module-level side effects remain the app's responsibility: register disposal
for timers and subscriptions that must not survive replacement. A runtime
failure cannot undo arbitrary side effects already performed by replacement
code or disposal callbacks.

Apps import their own files, `react`, `@gpuix/react` and its components, or
`solid-js`, `@gpuix/solid` and its components. Both run their production
builds, or their development builds under `--watch`. The nearest
`tsconfig.json` (or `jsconfig.json`) above a file picks
which framework its JSX compiles for, by `compilerOptions.jsxImportSource`
(`@gpuix/solid` or `@gpuix/react`), as TypeScript reads it; a file's own
`@jsxImportSource` comment isn't read. Without a config, the app is Solid if
its entry file imports `@gpuix/solid` or `solid-js`, and React otherwise.
Globals are the browser's basics: timers, `console`, `performance.now`,
`queueMicrotask`, `structuredClone`, and the buffered HTTP/abort APIs above,
plus a read-only `process` with `env`,
`argv` and `platform` (no `exit`, events or streams). `import.meta.url` is the
module's `file://` URL and `import.meta.main` is true in the entry file. An app
can import one of its own files as a string:

```tsx
import notes from "./notes.md" with { type: "text" }
```

The renderer's window methods work as under Node: focus and Tab navigation,
the text selection, scrolling, images, fonts, window controls and
`promptForPaths`. `gc()` runs a full collection, as Node's does under
`--expose-gc`. There is no file system or npm package loading yet. See
`docs/design/embedded-quickjs-runtime.md` for the plan.

## Experimental LuaX runtime

GPUIX also includes an experimental embedded Lua 5.4/LuaJIT renderer. LuaX
components execute inside Rust and reconcile directly into the retained tree,
without JavaScript or a napi mutation transport:

```bash
just start
```

LuaX supports React-style function components and the hooks `use_state`,
`use_reducer`, `use_ref`, `use_memo`, `use_callback`, `use_effect`, plus
`use_window_open` and `store.use_state`. The compiler fingerprints hook call
sites while the runtime also records hook kind and initializer Lua type. Live
reload therefore keeps current hook values across unrelated line and same-type
initializer edits, rejects same-type hook reorders, and resets only a component
whose hook signature actually changed. Handwritten `.lua` files remain
positional and cannot detect a swap of two same-kind, same-type hooks.

A Lua entry may return an application instead of one render function. Each
declared window is an independent retained root with its own component hooks,
focus tree, and native GPUI window, while every root executes in one Lua VM and
shares the same named stores:

```lua
local ui = gpuix
local app = ui.create_app()

ui.define_window(app, {
    id = "main",
    title = "Workspace",
    width = 1280,
    height = 800,
    render = MainWindow,
})
ui.define_window(app, {
    id = "inspector",
    title = "Inspector",
    width = 420,
    height = 360,
    open = false,
    render = InspectorWindow,
})

local function InspectorButton()
    local open = ui.use_window_open(app, "inspector")
    return <div onClick={function()
        if open then
            ui.close_window(app, "inspector")
        else
            ui.open_window(app, "inspector")
        end
    end}><text>{open and "Close inspector" or "Open inspector"}</text></div>
end

local function focus_main() ui.focus_window(app, "main") end
local function rename_main() ui.set_window_title(app, "main", "Edited workspace") end

return app
```

`create_app()` may be called once by an entry. `define_window(app, options)`
requires a unique non-empty `id` and a `render` function. `title` defaults to
the id, `width`/`height` to 800/600, `open`/`focus` to `true`, and `reposition`
to `false`. A reopened window restores GPUI's last native bounds, including its
position, size, and maximized/fullscreen restore state. Set `reposition = true`
to ignore remembered bounds and center the declared size on every open.
Opening an already-open window activates it. Closing a window disposes that
root's local hooks, effects, memo entries, and host handles; reopening starts
fresh local state without disturbing shared stores or other windows. Live
reload matches roots by window id and preserves compatible mounted state.
`use_window_open(app, id)` returns a reactive boolean and rerenders its
component when the window opens, closes through the API, or closes through the
native window controls.

The bundled `gpuix.drawer` component provides a resizable left, right, or bottom
edge surface. `gpuix.dock_layout` adds Zed-style dock chrome: bottom status-bar
buttons toggle panels, and each button's right-click menu moves its panel to the
left, right, or bottom. One panel can be visible on each edge. Hidden panels
remain mounted with GPUI `visibility: hidden`, so local hook values and memoized
rows survive closing and re-docking. `just start` opens the workspace example
with its activity panel in this dock layout.
The bundled `gpuix.icon` component exposes all 1,512 Phosphor 2.1.1 icons and
all six weights as `<Icon name="Activity" />`. The build packs SVG bytes into
the native binary, while Lua retains only a compact name/weight token; standalone
apps therefore need neither JavaScript nor loose icon files at runtime.

See [`docs/lua-runtime.md`](./docs/lua-runtime.md) for syntax, runtime commands,
the bundled controls, benchmarks, and current limitations.

In a Lua window, a focused element with `onClick` is activated by an
unmodified Enter or Space press and release. GPUI cancels the click if focus
moves or another key event intervenes, matching its native button behavior. Add
`tabIndex = 0` when a host element should participate in keyboard focus order.
Pointer presses follow the web too: a press on a plain child focuses its
nearest focusable ancestor (unless the child sets `pointerEvents = "none"`),
and a press on the background moves focus back to the window. React and Solid
controls such as `Button` and `Combobox` handle activation and focus in
JavaScript instead, so their windows get none of this.

### Lua HTTP requests

Standalone `gpx` Lua/LuaX applications expose asynchronous HTTP through
`gpuix.fetch(url, callback)` or `gpuix.fetch(url, options, callback)`. This works
with both Lua rendering models and uses the app's existing Rust HTTP/TLS client,
not a Lua networking dependency. Requests run off the UI thread; callbacks run
on the Lua application event loop and can update hooks, signals or shared stores.
Affected windows are reconciled after the callback returns.

```lua
local request = gpuix.fetch("https://example.com/api/items", {
    method = "GET",
    headers = { Accept = "application/json" },
    timeoutMs = 10000,
}, function(response, error)
    if error ~= nil then
        print("Request failed", error)
        return
    end
    if not response.ok then
        print("HTTP error", response.status)
        return
    end
    local data = response.json(response)
    print(data)
end)
```

Options are `method` (default `GET`), `headers` (a string-to-string table),
`body` (a binary-safe Lua string), and `timeoutMs` (default 30000, range
1–300000, covering headers and body). Unknown options, invalid headers and
invalid requests raise immediately, without retaining the callback. URLs must
be absolute HTTP(S) URLs without embedded credentials. GET/HEAD bodies are not
allowed. Redirects are returned as ordinary 3xx responses, not followed.

Completion calls `callback(response, nil)` for every HTTP status, including
4xx/5xx. The response has `status`, `ok` (status 200–299), `headers`
(lowercase names, repeated values comma-joined), and `body` (a binary-safe Lua
string). `response.json(response)` decodes that body using JSON and raises on
invalid JSON; the receiver is explicit, with no Lua colon syntax. JSON nulls
use mlua's null sentinel rather than removing table entries.
Transport, timeout and response-size failures call `callback(nil, error)` with
an error string. Callback errors are logged by the app event loop.

Fetch returns an opaque request handle. `gpuix.cancel_fetch(request)` cancels
pending work, releases its callback and suppresses completion, returning true
only when a request was still pending. Repeated cancellation is safe. Ignoring
or dropping the handle does not cancel a request. Requests are application-wide,
not automatically owned by a window or component: cancel in a hook effect
cleanup or `solid.on_cleanup` when the result should not outlive its owner.
Start requests from effects or event handlers, not on every render.

There are at most 64 pending requests per Lua runtime, with an 8 MiB limit on
each request and response body. Responses are buffered; streaming, uploads from
files, automatic cookies, retries and browser CORS enforcement are not provided.
`--check` and the synchronous Lua test renderer do not execute queued network
requests. Applications remain trusted rather than sandboxed; network permission
enforcement is not implemented. Development launches expose these requests in
the native inspector's Network tab through the shared HTTP client.

### Mahina (formerly Lune) embedding experiment

[`serialexp/lune`](https://github.com/serialexp/lune) now calls its language
Mahina. It is Lua-shaped, not an interchangeable Lua C API implementation.
GPUIX's normal `gpx` Lua runner still uses `mlua` with Lua 5.4 or LuaJIT;
it does **not** accept a Mahina engine flag.

An opt-in, **headless** integration probe runs the shared
`packages/lua/gpuix/solid.lua` with Mahina's safe Rust embedding API and writes
directly to the real `RetainedTree`. There is no JavaScript, JSON transport,
or subprocess IPC in that path. Numeric host IDs stay in the guest. Child
arrays are read into Rust and passed to `replace_children`; strings are copied
into retained text, so this is not a zero-copy bridge.

The probe mounts nested keyed rows, updates a selection through signals, and
reverses the list. It checks identity preservation, two-label updates,
removed-row cleanup, and unmount cleanup. It reports VM/library setup,
first mount, warmed update median/max, and list-reversal median separately.
Updates use 200 warmup calls by default (`WARMUP` overrides this), followed
by 30 measured calls; reversals use ten measured calls after the correctness
checks.
The `lua` engine runs the **same probe adapter and workload**, not GPUIX's full
production arena/hook host. These are integration comparisons, not GUI frame
times or a performance comparison against the complete `gpx` runtime.

Download and verify the `mahina-bundle-v0.1.2.tar.gz` asset from
[Mahina v0.1.2](https://github.com/serialexp/lune/releases/tag/v0.1.2), then
extract it outside the repository. Set `MAHINA_PREBUILT_ROOT` to its `lib`
directory (containing Rust target-triple subdirectories):

```sh
cd packages/native
export MAHINA_PREBUILT_ROOT=/absolute/path/mahina-bundle-v0.1.2/lib
cargo run --release --features mahina-experiment --example bench_mahina -- mahina 1000
cargo run --release --features mahina-experiment --example bench_mahina -- mahina-no-jit 1000
cargo run --release --features mahina-experiment --example bench_mahina -- lua 1000
cargo test --release --features mahina-experiment --example bench_mahina
# Same Lua workload with LuaJIT instead of Lua 5.4:
cargo run --release --no-default-features --features test-support,luajit,mahina-experiment \
  --example bench_mahina -- lua 1000
```

The dependency is pinned to the bundle's source commit. Without a prebuilt
library its build script requires that commit's exact Zig toolchain. Mahina's
native tracing JIT currently targets Linux x86-64 only; on macOS ARM64 the
default engine uses tracing/IR interpretation, while `mahina-no-jit` disables
tracing. Do not interpret Mac results as native-JIT results.

This is not yet a general Mahina application runner: the probe exposes only
node creation, text, child replacement, root assignment and destruction.
Mahina does not yet parse Lua's `f { ... }` shorthand; use `f({ ... })`.
Styles, event payloads, React-like hooks, LuaX loading, bundled widgets,
windows, reload, and application services still need a Mahina host adapter.
See [the integration notes](docs/design/mahina-integration.md).

### Experimental Lua signal core

`solid.use_store(store, selector?, equality?)` connects an existing
`gpuix.create_store` store to Solid. Call it inside a mounted owner; it returns
a signal accessor, subscribes once, and unsubscribes when that owner is disposed
(including removed Show branches/list rows and closed windows).
Without a selector it reads the whole state. Equality defaults to Lua `==`;
an optional `equality(previous, next)` skips unchanged selections and preserves
the previous selected value. Reducers should replace state rather than mutate
the same table in place.

```lua
local count = solid.use_store(store, function(state) return state.count end)
-- Inside a Solid LuaX mount:
<text>Count: {count()}</text>
-- Existing dispatch API is unchanged:
store.dispatch({ type = "increment" })
```

Multiple windows can subscribe to the same store; only dependent bindings
update, without rerunning Solid component factories. React-style
`store.use_state` subscriptions can coexist with Solid subscriptions.

`require("gpuix.solid")` provides independent fine-grained reactivity:
`create_signal(initial)` returns read/write functions; `create_root(callback)`
passes an explicit owner and returns the callback result and owner;
`create_effect(callback)` tracks signal reads and requires an owner;
`batch(callback)` coalesces updates; `untrack(callback)` reads without subscribing;
`on_cleanup(callback)` runs before an effect reruns or its owner is disposed;
and `dispose(owner)` recursively releases subscriptions and cleanup callbacks.
Writes are synchronous, skip equal values, and accept updater functions.
Dependencies are replaced on each effect run. Owners require explicit disposal.

`create_memo(callback)` requires an owner and returns a read-only accessor.
It computes immediately, caches the result, and tracks/replaces dependencies
on each recomputation. Multiple readers share that cached result. Equal results
(Lua `==`) do not notify dependent effects. Memos update before effects, including
chained/diamond dependencies; reading an invalidated memo inside `batch`
recomputes it immediately. Disposal releases dependencies and freezes its last
cached value. Callbacks should derive values without writing signals.
Function and nil results are supported.

```lua
local doubled = solid.create_memo(function() return count() * 2 end)
-- Inside a Solid LuaX mount:
<text>Doubled: {doubled()}</text>
```

`create_selector(source)` requires an owner and returns `is_selected(key)`,
which tells whether `source()` equals `key` (Lua `==`). When the selection
changes, only the computations that read the old or the new key re-run, so a
list where every row asks whether it is selected updates two rows instead of
all of them. Keys must not be nil or NaN. Outside a computation,
`is_selected` compares without subscribing. Once the owner it was created in
is disposed, it stops updating.

```lua
local is_selected = solid.create_selector(selected)
-- In a For row:
<div style={function() return is_selected(item().id) and active or idle end} />
```

The experimental native binding path supports `solid.mount(component)`,
`solid.text(read)` and `solid.bind_style(handle, read)`. Use `mount` inside the
entry render function: it constructs an owned subtree and disposes its effects
when the window unmounts, the runtime drops, or the subtree is rebuilt.
Text/style bindings update existing native nodes after event handling without
rerunning the component or reconciling the tree. Styles replace the complete
base style rather than merging a patch. A binding whose value is unchanged
(Lua `==`) skips the host call, so return a new style table rather than
changing one in place. A binding assumes it is the only writer of its
property: if something else sets it too, the binding won't set it back until
its own value changes. Keep hooks out of these experimental
subtrees; hook-driven renders still rebuild them.

```lua
local solid = require("gpuix.solid")
local count, set_count = solid.create_signal(0)

return function()
    return solid.mount(function()
        local label = solid.text(function() return "Count: " .. count() end)
        local button = gpuix.div {
            children = { label },
            tabIndex = 0,
            onClick = function() set_count(function(value) return value + 1 end) end,
        }
        solid.bind_style(button, function()
            return { width = 120 + count(), height = 40 }
        end)
        return button
    end)
end
```

`require("gpuix.host")` is the shared Lua host facade, exposing `text(value)`,
`set_text(handle, value)`, `set_style(handle, style)` and `on_root_cleanup(callback)`.
It contains no signal or hook semantics and retains no application receiver.
The underlying bridge exposes `gpuix.set_text(handle, value)` and
`gpuix.set_style(handle, style)` as queued updates, flushed at mount/event
boundaries; `gpuix.on_root_cleanup(callback)` registers root lifecycle cleanup.
Updates targeting removed handles are discarded. Setters invoked outside those
boundaries do not schedule an independent native frame yet.

For automatic text/style bindings, put `--!gpuix solid` on the **first line** of
each `.luax` module. Inside `solid.mount`, `<text>Count: {count()}</text>` tracks
its interpolations; host `style={...}` and `<text content={...}>` expressions are
tracked too. Event handlers remain ordinary functions. Modules without the
directive keep the React-style eager behavior. Imported modules opt in separately.
Component props, ordinary conditional children, and lists are still
eager; use `solid.Show` for reactive branches and `solid.For` for keyed lists.
The complete shared/React/Solid library split remains pending.

`solid.Show { when = accessor, render = factory, fallback = optional_factory,
testId = optional_id, style = optional_style }` creates a stable **div slot**.
In Solid LuaX, import `local Show = solid.Show` and use
`<Show when={visible} render={function() return <text>Visible</text> end} />`.
Factories are lazy and return one fresh host subtree (or nil); eager children
are not supported. Lua truthiness decides which factory runs. Changes that keep
the same truthiness preserve branch nodes, effects and local signals. Switching
branches disposes the old owner, removes its native nodes and event handlers,
and creates a new owner. Re-showing starts with fresh branch-local state.
Nested Show slots are supported. The slot is a real layout element, not a fragment.
Solid-mode function components execute directly, without the React hook wrapper;
they must not use React-style hooks.

`solid.For { each = accessor, key = key_function, render = factory,
testId = optional_id, style = optional_style }` creates a stable div slot.
`each()` returns a dense array; keys must be unique strings or numbers.
The factory receives **item and 1-based index accessors**, not plain values:

```lua
local For = solid.For
<For each={items} key={function(item) return item.id end}
    render={function(item, index)
        return <text>{index()}: {item().title}</text>
    end} />
```

Each factory returns one fresh host subtree. Matching keys preserve native
node IDs, effects and row-local signals across reorder and item replacement;
item/index bindings update without rerunning the factory. Removed rows are
disposed, and re-added keys start fresh. Empty arrays render an empty slot.
Other row props remain eager unless explicitly bound.

`solid.Index { each = accessor, render = factory, testId = optional_id,
style = optional_style }` uses the same div slot and dense-array contract,
but identity belongs to the **position**, with no key function. Its factory
receives a reactive item accessor and a fixed **1-based index number**:

```lua
local Index = solid.Index
<Index each={values} render={function(item, index)
    return <text>{index}: {item()}</text>
end} />
```

Replacing or reordering values updates item bindings without rerunning
factories; node IDs and row-local state stay at their positions. Growing the
array mounts new tail rows; shrinking disposes removed tail rows. Regrowing
starts those rows with fresh state. Duplicate values are allowed, and an empty
array disposes all rows. Like For, factories return one fresh host subtree and
other row props remain eager unless explicitly bound. Use For when state
should follow an item, and Index when it should stay with a slot.

The shared host API provides `set_children(slot, handles)` (also
`gpuix.set_children`) for ordered child replacement. It accepts fresh subtrees
or handles already mounted directly in that slot, never another parent's
children. A fresh subtree must come from the current render or event, which
`set_children` checks when it is called; duplicate handles and handles
mounted elsewhere are rejected when the batch is applied.
Only newly added rows are materialized; retained rows are moved, not rebuilt.

The shared host API also provides `set_child(slot, child)` (and
`gpuix.set_child`) to queue replacement with a fresh subtree or nil. Existing
mounted handles cannot be reused as fresh children. Removal discards updates to
the old handles; only the replacement subtree is materialized, not the parent.

Run the explicit-binding demo from the repository root:

```sh
(cd packages/native && bun run build:embedded)
cargo run --release --manifest-path packages/native/Cargo.toml --features quickjs --bin gpx -- examples/solid-counter.lua
```

Use `examples/solid-counter.luax` instead to try automatic bindings and compare
For/Index local-state behavior while adding and reversing rows.

Run `just start-solid` for `examples/solid-workspace/main.luax`: a separate
workspace with a keyed sidebar, memo-derived details, an Index activity list,
a disposable Show panel, a native input, tooltip, combobox and shared-store
inspector window. The Tools status button opens a dock panel containing a
standalone resizable drawer; right-click it to move the panel between edges.
Reversing rows preserves their visit counters; hiding/reopening activity resets
its panel-local counter. The React-style workspace remains available via
`just start`. This is a separate example, not an identical copy of that workspace.
The input is controlled: sending clears both the store draft and native input.
The **Look up public IPv4** button calls `https://api.ipify.org?format=json`
only when clicked, showing loading, success or error feedback. Pending lookups
are cancelled when the window's owner is disposed. Open the native inspector's
Network tab to inspect the request.
Header, activity-counter and inspector actions use the shared Solid Button
component, with the same focus styling as the other workspace controls.
Existing watch behavior applies; saving rebuilds Solid
owners rather than preserving their local signals.

Solid LuaX host custom props such as `value`, `placeholder`, `readOnly`,
`tabIndex` and `source` track their expressions automatically. Outside LuaX,
`solid.bind_prop(handle, name, accessor)` installs an owner-scoped binding;
`host.set_prop(handle, name, value)` and `gpuix.set_prop` queue individual
custom-prop updates. Nil removes the prop. Updates preserve node identity and
unrelated props, flush at existing mount/event boundaries, and stop on disposal.
This does not add new native prop support: for example, `checked` or `disabled`
only work where the receiving element already supports them. Component props
remain eager, so bundled hook-based widgets still need a Solid adaptation.
Events and structural props (`key`, `children`, `autoFocus`, `testId`, `ref`,
`className`) stay eager; `set_prop` rejects them, style and content.
Input value echoes retain the existing caret/selection behavior; a deliberate
external replacement uses the existing input reset behavior.

#### Solid controls

Solid-native controls are `gpuix.solid.button`, `gpuix.solid.checkbox`,
`gpuix.solid.radio_group`, `gpuix.solid.select`, `gpuix.solid.combobox`,
`gpuix.solid.tooltip`, `gpuix.solid.drawer` and `gpuix.solid.dock_layout`.
Alternatively, `require("gpuix.solid.controls")` exports `Button`, `Checkbox`,
`RadioGroup`, `Select`, `Combobox`, `Tooltip`, `Drawer` and `DockLayout`.
These require a mounted Solid owner and use signals,
not hooks; the original `gpuix.*` components are unchanged.

Checkbox and radio indicators center their marks inside non-shrinking boxes;
radio selection uses a geometric dot rather than a font-dependent bullet.

Component props are eager in LuaX, so pass **accessors**, not accessor results,
for reactive controlled values:

```lua
local Checkbox = require("gpuix.solid.checkbox")
<Checkbox checked={checked} onCheckedChange={set_checked} label="Enabled" />
```

Button supports reactive `disabled`/`tabIndex`, `style(state)`, eager children,
`testId`/`autoFocus`, and click/focus/blur/key/mouse-enter/mouse-leave callbacks.
Disabled buttons leave tab order and suppress clicks. Checkbox supports
reactive `checked`, `disabled`, `label` and `tabIndex`, `defaultChecked`,
`onCheckedChange(boolean)`, `style(state)`, `indicatorStyle(state)` and `testId`.
Both its label/root and indicator activate it.

RadioGroup supports reactive `options`, `value`, `disabled`, `defaultValue`,
`onValueChange(value)`, `style({value})`, `itemStyle(state)`,
`indicatorStyle(state)` and `testId`. Options have unique string/number
`value` keys, optional `label` and `disabled`. Rows retain identity on reorder;
the selected (or first enabled) row is the tab stop. Arrow keys select/focus
the next enabled row; Enter/Space use normal native click activation.

Select supports reactive `options`, `value`, `open`, `disabled`, `placeholder`,
`tabIndex`, `side`, `align`, `sideOffset`, `collisionPadding`, `priority`;
`defaultValue`/`defaultOpen`, `onValueChange(value)`/`onOpenChange(boolean)`,
`testId`, and `style`/`triggerStyle`/`contentStyle`/`itemStyle` state callbacks.
Its anchored menu uses keyed rows; Up/Down highlight enabled options,
Enter/Space choose, Escape/outside press close. Choosing or closing restores
trigger focus (outside presses do not steal focus back). Controlled props emit callbacks; uncontrolled props retain
signal-local state. Style states expose `disabled` and control-specific
`checked`, `selected`, `option`, `value`, `open` or `highlighted`.
Custom Select render callbacks are not yet supported in this Solid version.
The Solid workspace showcases all eight controls.

**Combobox** supports reactive `items`, `value`, `inputValue`, `open`,
`multiple`, `disabled`, `readOnly`, `autoHighlight`, `tabIndex`, `placeholder`
and `emptyText`; initial `defaultValue`, `defaultInputValue`, `defaultOpen`;
and `onValueChange`, `onInputValueChange`, `onOpenChange`. Items are a dense
array of unique string/number values or `{ value, label?, disabled? }` objects.
Multiple selection reads/emits arrays and toggles values without closing.
The input remains mounted while keyed result rows are filtered/reordered.
Filtering is memoized: the default is a trimmed, case-insensitive substring
match, `filter = false` disables filtering, and `filter(option, query)` provides
a custom matcher. Disabled options are skipped. Up/Down and Ctrl+N/P highlight,
native input submission chooses, and Escape/Tab/outside press close. Choosing
returns focus to the input. Disabled comboboxes are read-only, leave tab order,
and hide their menus; `readOnly` alone prevents typing, not option selection.
Selection and input query are independent controlled values; use
`inputValue`/`onInputValueChange` when external changes must control the text.
It also accepts `style`, `inputStyle`, `contentStyle`, `itemStyle`, `emptyStyle`
state callbacks, `testId`, and Select's placement props.
`renderItem(item_accessor, state_accessor)` is a lazy per-key factory.

**Tooltip** supports reactive `open`, `content`, `tabIndex`,
`disableHoverableContent`, the placement props, `defaultOpen`, `onOpenChange`,
`testId`, `style`, `triggerStyle` and `contentStyle`. Eager children form the
trigger. Hover/focus open immediately; leave/blur, press/click and Escape close.
There is no delay/timer option. `renderContent(state_accessor)` creates a
fresh owned popup subtree per opening; closing disposes it.

**Drawer** supports reactive `side` (left/right/bottom), `open`, `size`,
`minSize`/`maxSize`, `resizable`, `resizeHandleSize`, `resizeTabIndex` and
`keepMounted`; initial `defaultOpen` (true) and `defaultSize` (320 sides,
240 bottom); `onOpenChange`, `onSizeChange`, `onResizeStart`, `onResizeEnd`;
`testId`, `style`, `contentStyle` and `resizeHandleStyle`. Sizes are clamped
(defaults 160–720; require `0 <= minSize <= maxSize`). All three mouse handlers
live on the resize handle so GPUI's existing press-armed capture applies.
Arrow keys resize by 8, Shift by 32, Home/double-click restore the initial size;
changing side, disabling resize, or closing cancels an in-progress drag.
The stable drawer root collapses/hides when closed. Lazy
`renderContent(state_accessor)` is disposed on close unless `keepMounted`
is true. Eager children are always kept mounted and cannot use
`keepMounted = false`; use a lazy factory for disposable content.
`renderTrigger(state_accessor)` creates a closed-state trigger.
State exposes `open`, `side`, `size`, `close()`, `setOpen(value)`,
`setSize(value)`.

**DockLayout** supports reactive `panels`, eager workspace children, `testId`,
`style`, `workspaceStyle`, `contentStyle`, `statusBarStyle`, `buttonStyle`,
`activeButtonStyle`, `menuStyle` and `menuItemStyle`; callbacks
`onPanelToggle({id, open, position})`,
`onPanelPositionChange({id, position, previousPosition})` and
`onPanelSizeChange({id, size})`. Panel definitions have unique string/number
`id`, `position` (default right), `label`/`buttonLabel`, `defaultOpen`,
`defaultSize`, `minSize`/`maxSize`, `resizable`, `resizeHandleSize`,
`resizeTabIndex`, `tabIndex`, `hideButton`, the drawer style fields,
`buttonStyle`/`activeButtonStyle`, and resize start/end callbacks.
`render(state_accessor)` creates a panel's content once per ID;
`renderButton(state_accessor)` creates its status button.
Panel state exposes `id`, `open`, `position`, `size`, `close()`, `toggle()`;
button state exposes `id`, `active`, `position`. Body state and node IDs
survive hiding, resizing and moving left/right/bottom. Hidden panel roots remain
in the retained tree; GPUI visibility keeps them out of painting/hit testing.
Removing an ID disposes its body and forgets stored size/position; re-adding
starts fresh. Same-ID definition updates preserve the existing content factory
(use accessors inside it); changing that factory requires a new ID or remount.
There is one open panel per edge; activating/moving into an occupied edge emits
a close callback for the displaced panel. Status buttons group left at the
start and bottom/right at the end, separated only when both end groups exist.
Right-click opens an anchored docking menu; arrows highlight, Enter/Space
choose, Escape/outside press close. Choosing or Escape restores status-button
focus; button IDs/state survive moves between edges. Outside presses do not
steal focus back. Center margins track active edge sizes.
Automatic definition removal/normalization does not emit user-action callbacks.

Style callbacks receive ordinary current-state tables. The four latter widgets
merge table overrides into defaults; Drawer/panel styles must return tables
because the widget also sets dimensions and edges. Render callbacks, in
contrast, receive **accessors**, so their factories run once while expressions
such as `<text>{state().size}</text>` stay reactive. Call state actions explicitly
(`state().setSize(300)`, not colon syntax), and retain them only within their
owner's lifetime.

#### Application manifests and standalone packaging

Define an application's development and packaging settings in `gpuix.json`:

```json
{
  "schemaVersion": 1,
  "name": "My App",
  "identifier": "com.example.my-app",
  "version": "0.1.0",
  "entry": "main.luax",
  "files": ["main.luax", "components", "assets"],
  "icon": "AppIcon.icns",
  "linux": {
    "packageName": "my-app",
    "maintainer": "Your Name <you@example.com>",
    "description": "My desktop application",
    "icon": "assets/app.svg",
    "categories": ["Utility"]
  },
  "macos": {
    "minimumSystemVersion": "14.0",
    "category": "public.app-category.utilities"
  }
}
```

- `schemaVersion` must be `1`. `name`, reverse-domain `identifier`, numeric
  `major.minor.patch` `version`, `entry` and a nonempty `files` list are required.
  The entry can be Lua, LuaX, JavaScript, TypeScript or JSX, as supported by `gpx`.
- Entry and file paths are relative to the manifest directory. `files` explicitly
  lists files or recursively included directories; `"."` includes the whole
  directory. There are no globs, automatic import discovery or ignore patterns.
  Include every imported module, asset and relevant `tsconfig.json` within that
  root. Dependencies outside the root must be moved or bundled into it first.
  Absolute paths, parent traversal, symlinks and special files are rejected in
  the payload. Do not include secrets, output folders or `node_modules` casually.
- Optional `icon` names a macOS `.icns` file, relative to the manifest (it may
  reside outside the payload root). It defaults to the GPUIX app icon and is
  independent of the code-controlled tray icon. It is copied into macOS bundles,
  not installed on bare executables.
- Optional `macos.minimumSystemVersion` defaults to `14.0` and cannot be lower
  than 14. `macos.category` defaults to `public.app-category.developer-tools`.
  These configure bundle metadata; this does not cross-compile or build a
  universal binary. Unknown manifest fields are rejected. Permissions are not
  implemented: applications remain trusted and unsandboxed.

```sh
bun scripts/app.ts dev path/to/gpuix.json -- --watch
just package examples/solid-workspace/gpuix.json
gpx package path/to/gpuix.json --format binary --output dist/my-app
gpx package path/to/gpuix.json --format deb
```

The development command builds release `gpx`, reads source files directly, and
on macOS wraps it in `dist/dev/<name>.app` with the manifest's name and icon,
and its identifier suffixed with `.development`.
Launcher arguments follow `--`; terminal logs and watching work normally. The
runner also accepts `gpx --manifest path/to/gpuix.json [launcher options]` without
building a development bundle. Application window titles remain controlled by
the application or `--title`. Changing the manifest or app icon requires restart.

`gpx package gpuix.json [--format app|binary|deb] [--output PATH]` is the packaging
CLI; `gpx package --help` shows its options. `just package MANIFEST` builds and
invokes that command from a checkout. **An installed `gpx` packages applications
by itself: no GPUIX checkout, Bun, Rust or compiler is required.** The native
packer copies its own runner and inserts an application archive; it never
recompiles GPUIX or invokes JavaScript build helpers. The runner already contains
the script engines and embedded framework libraries. `GPUIX_SOURCE_DIR` and the
old compile-time `GPUIX_APP_PAYLOAD` mechanism are no longer used.
Manifest and explicit output paths resolve from the caller's working directory,
with default outputs under that directory's `dist`. Packaging targets the
installed runner's OS, architecture and native feature set; cross-compilation
and universal Mach-O runners are not supported. Choose a runner that contains
the script runtime your app needs.

Binary packaging needs only the runner and your application files on Linux and
Windows. macOS binary and app packaging additionally use the system `codesign`
tool for ad-hoc signing; Debian packages need the tools documented below. Default
icons are embedded in `gpx`, so they do not require a checkout either. The existing
runner is never overwritten. Repackaging from an already-packaged executable
replaces its archive rather than accumulating copies of previous applications.
On macOS, the archive is included in the Mach-O link-edit region before signing;
startup locates it before the signature, including after the app is re-signed.
Windows Authenticode certificates are removed from copied runners; generated
Windows binaries are unsigned and signing them afterward is not yet validated.

No source sidecars or installed Lua/Node/Bun runtime are needed on the user's
machine. The first archive format is uncompressed and contains source, not
obfuscated code. Input files are limited to 384 MiB in total and the encoded
archive to 512 MiB. Each launch reads its archive without reading the whole
executable and extracts its
payload to a private temporary directory kept for the application lifetime and
removed on normal shutdown. Imports, native asset paths and ordinary file APIs
therefore work without a separate virtual filesystem. Development and packaged
manifest launches use the application root as their working directory; do not
store persistent user data there. Abnormal termination may leave temporary files.
See [native packaging internals](docs/design/native-packaging.md) for the archive
layout, executable/signature handling and validation strategy.

Default output is `dist/<name>.app` on macOS and a standalone executable in
`dist` on other hosts. `--format binary` explicitly emits just the executable;
`--format app` requires macOS. `--format deb` requires Debian/Ubuntu Linux and
produces an installable package (details below). `--output PATH` overrides the destination and
replaces an existing output after the new package validates; a failed build
preserves the previous output. Output files must not be included in the payload
or overwrite the runner, manifest, working directory or application source
directory. Binary and Debian outputs cannot replace existing directories.
macOS outputs are ad-hoc signed, not
notarized. The command validates the result with `--check` before reporting
success, with a 60-second startup limit; this catches missing startup
imports/assets, not every lazy code path.
Embedded applications reject `--watch` and `--dev-server`; use the manifest's
development command instead. `--check` works without source files. The older
`Contents/Resources/app` layout is still supported by unembedded runners.
The Desktop distribution workflow builds on native macOS, Linux and Windows
runners; it does not cross-compile. Linux/Windows validation runs in CI, not on
the macOS development host.

#### Debian / Ubuntu packages

On a native Debian/Ubuntu host with `gpx`, install `dpkg-dev` and
`desktop-file-utils` (plus the system libraries required to run GPUIX), then run:

```sh
gpx package path/to/gpuix.json --format deb
sudo apt install ./dist/my-app_0.1.0_amd64.deb
```

The manifest's optional `linux` object supports:

- `packageName`: Debian package and executable name; defaults to the lowercase
  application identifier. Names must use Debian's lowercase package-name syntax.
- `maintainer`: required for `.deb`, in `Name <email>` form. The Solid demo uses
  placeholder contact metadata; replace it before publishing your own package.
- `description`: optional single-line summary, defaulting to the app name.
- `icon`: optional SVG path relative to the manifest, independent of macOS and
  tray icons; defaults to the GPUIX SVG. It may live outside the payload root.
- `categories`: optional desktop-menu category array, defaulting to `["Utility"]`.

Output defaults to `dist/<packageName>_<version>_<architecture>.deb`;
`--output path.deb` overrides it. Native `amd64` and `arm64` ELF executables are
supported; CI currently builds `amd64` on Ubuntu 24.04. The package installs
the embedded executable under `/usr/bin`, a `.desktop` launcher under
`/usr/share/applications`, and a scalable icon under the hicolor icon hierarchy.
No application sources, Bun or Lua installation are required on the user's machine.

Linked-library dependencies are derived with
[`dpkg-shlibdeps`](https://manpages.debian.org/bookworm/dpkg-dev/dpkg-shlibdeps.1.en.html);
GPUI's runtime-loaded Vulkan, windowing and font libraries are declared as well.
Package ownership is set to root without requiring root to build. The launcher
is checked with `desktop-file-validate`. Use `apt install ./file.deb` to resolve
dependencies, and `sudo apt remove <packageName>` to uninstall it. A working
graphics session and compatible Vulkan driver are still required for the GUI.
These are unsigned local-install packages, not a signed apt repository or
Flatpak. A build on Ubuntu 24.04 does not guarantee older-distribution support.

#### Package the Solid workspace (macOS)

Run `just package-solid` on macOS with Rust and Xcode command-line tools
installed, plus Bun for building embedded framework bundles. It builds the
release `gpx` runner with vendored Lua 5.4 and QuickJS, copies the example's
Lua/LuaX modules and assets into the executable using
`examples/solid-workspace/gpuix.json`, and produces:

- `dist/GPUIX Solid.app`
- `dist/GPUIX-Solid-macos-arm64.zip` (or `x86_64` on an Intel build host)

Drag the app to Applications and launch it normally. Users do not need Rust,
Node, Bun or Lua installed; the bundle is independent of the repository and
working directory. It targets macOS 14 or newer and the build host's architecture
(not a universal binary). Framework Lua modules are embedded in the runner.
The packaged runner defaults to its embedded manifest entry when no source
argument is supplied; an explicit source path overrides it.
`"dist/GPUIX Solid.app/Contents/MacOS/GPUIX Solid" --check` validates the bundled
application without opening windows.

The package uses the manifest's Dock/Finder icon, also used in development.
The example points to `scripts/assets/AppIcon.icns`
(source: `scripts/assets/app-icon.svg`); choose your own `icon` path to brand
an application. No runtime API is needed.
By default the package is ad-hoc signed and **not notarized**.
Downloaded test builds may be blocked by Gatekeeper. Packaging does
not include updater or installer infrastructure.

The **Desktop distribution** GitHub Actions workflow builds an Apple Silicon ZIP
on relevant pushes to `main` or `wip`, or manually from the Actions tab when
the workflow exists on the default branch. Download it
from the run's artifacts. Automatic builds are ad-hoc signed. For a public
distribution, manually run the workflow with **sign** enabled: it imports a
Developer ID Application certificate into a temporary keychain, signs with
the hardened runtime and secure timestamp, submits to Apple's notary service,
staples and validates the ticket, and then creates the final ZIP. Signing
credentials are removed even on failure. This does not publish a GitHub release.

The same workflow also packages the Solid workspace on Ubuntu 24.04 x64 and
Windows x64, producing `GPUIX-Solid-linux-x64.tar.gz` and
`GPUIX-Solid-windows-x64.zip`, plus an installable
`gpuix-solid_<version>_amd64.deb` as the primary Linux package. The tarball remains
a portable/debug artifact. Linux/Windows artifacts are unsigned;
the optional **sign** input applies only to macOS. Each platform runs a
source-free `--check` startup check, then runs the same native UI suite on
the distributed package built with `test-support`. macOS and Windows unpack
their ZIP archives to a temporary installation directory. Linux installs the
`.deb` with apt, verifies its launcher and icon, and runs the suite inside
Xvfb using Mesa's software Vulkan driver before uninstalling it.

The suite asserts startup, mouse and keyboard input, layout changes, and
state reset at a shared 960×600 logical window size. It captures four named screenshots using GPUI frame readback on
macOS and Windows and X11 window capture on Linux. Download the
`desktop-ui-*` artifacts for the original PNGs, HTML/JSON reports, logs,
and tree evidence. The comparison job publishes side-by-side images and
pairwise scores in `desktop-screenshot-comparison`. It normalizes pixel density
and softens antialiasing differences before comparison, checks aspect ratios,
and fails on missing, blank, or materially different frames. Its starter
limits are 6% aspect drift, 8/255 mean RGB difference, and up to 10% of
normalized pixels with a channel difference above 24/255.

Linux needs GPUI's windowing, Vulkan, and font libraries. CI covers Ubuntu
24.04. The Windows build is a portable MSVC executable. Flatpak, Windows
installers, app icons, signing, and OS-level input checks remain follow-ups.

All three platform jobs also test an isolated installed runner with Bun and
Cargo removed from its PATH, running outside the checkout: it packages
Lua and React/TypeScript fixtures, checks embedded imports/assets, repackages an
existing output, verifies failure preserves the old output, and on macOS builds
a signed `.app` using the embedded default icon. These are startup tests, not
GUI-paint tests. CI builds `gpx` from source first; packaging an app afterward
does not rebuild it.

Configure these repository secrets (or organization secrets granting this
repository access) before enabling signing:

| Secret | Value |
| --- | --- |
| `MACOS_CERTIFICATE_P12_BASE64` | Base64-encoded export of a Developer ID Application certificate **and private key** |
| `MACOS_CERTIFICATE_PASSWORD` | Password protecting that P12 export |
| `MACOS_SIGNING_IDENTITY` | Full `Developer ID Application: Name (TEAMID)` identity |
| `APPLE_ID` | Apple account used for notarization |
| `APPLE_TEAM_ID` | Apple Developer team ID |
| `APPLE_APP_SPECIFIC_PASSWORD` | App-specific password for that account |

Never commit the certificate, private key, or passwords. Being under the
`serialexp` organization does not alone grant access to its signing secrets;
their repository access policy must include this repository. Missing credentials
fail a requested signed build rather than silently producing an unsigned one.
Fork pull requests never trigger this workflow.

Locally, `MACOS_SIGNING_IDENTITY` selects a certificate already in your keychain.
Set `MACOS_NOTARIZE=1` plus the three `APPLE_*` variables above to also notarize
and staple when running `just package-solid`. Apple's
[notarization documentation](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
describes the Developer ID and hardened-runtime requirements.

## Status

- [x] React reconciler with mutation-based protocol
- [x] Solid 2 universal JavaScript adapter
- [x] Embedded QuickJS React/Solid apps with native TypeScript/JSX compilation
- [x] React Fast Refresh and Solid component hot refresh under `gpx --watch`
- [x] Embedded Lua/LuaX with React-like hooks and Solid-like reactive libraries
- [x] Atomic `applyBatch()` mutation transport through napi-rs and wasm-bindgen
- [x] RetainedTree (Rust-side element storage)
- [x] Style mapping (CSS properties → GPUI style methods)
- [x] Mouse events (click, mouseDown, mouseUp, mouseMove, mouseEnter, mouseLeave)
- [x] Click outside (`onMouseDownOutside`)
- [x] Scroll wheel events with delta and touch phase
- [x] Scrollable containers (`overflow: "scroll"`) with persistent scroll state
- [x] Programmatic scroll API (`scrollTo`, `scrollToItem`, `scrollIntoView`, `getScrollOffset`)
- [x] Keyboard events (keyDown, keyUp) with focus management
- [x] Focus/blur events with automatic FocusHandle creation
- [x] GPU-backed test renderer with screenshot capture
- [x] Standalone build (pinned GPUI platform dependencies)
- [x] Native text input and multiline textarea
- [x] Image and SVG elements (`<img>`, `<svg>`), plus `setImage` / `setImagePixels` on `<img>` refs
- [x] Virtual lists (`<virtual-list>`)
- [x] Native text components (`<code>`, `<diff>`, `<markdown>`)
- [x] Cross-element text selection
- [x] Text highlighting and search (`highlight`, `useTextSearch`)
- [x] Headless Select, Combobox, and Tooltip
- [x] Native hover, active, focus, and focus-visible styles
- [x] Window title (`setWindowTitle`)
- [x] Native window controls (`minimizeWindow`, `zoomWindow`, `toggleFullscreen`)
- [x] Window chrome (`titlebarTransparent`, `windowBackground`, traffic-light position)
- [x] macOS menu bar with the standard shortcuts (`appName`)
- [ ] App-declared menus and menu callbacks
- [x] Background launch (`focus`, `show`, `activateWindow`)
- [x] Last window close quits the process
- [x] Runtime errors keep the macOS window alive and show a stack overlay
- [x] Debug frame overlay (`debugFrameOverlay` / `setDebugFrameOverlay`)
- [ ] Canvas element
- [x] Multiple windows in the embedded Lua runtime
- [ ] Multiple windows in the React renderer
- [x] JS remount under `bun --hot` (`render()` keeps the native window)
- [ ] React Refresh during `bun --hot` (needs a Bun runtime transform)
- [ ] Hot reload of the native `.node` addon. `bun run dev` rebuilds and restarts. Native modules cannot unload.
- [x] Native `motion.div` transitions with deterministic frame capture
- [x] `AnimatePresence` exit transitions for `motion.div`

## Documentation

See [AGENTS.md](./AGENTS.md) for the repository map, architecture,
communication flow and contributing guide. [CURRENT_TASK.md](./CURRENT_TASK.md)
is a dated engineering handoff; [TODO.md](./TODO.md) lists follow-ups.

## License

[Apache-2.0](https://github.com/remorses/gpuix/blob/main/LICENSE)
