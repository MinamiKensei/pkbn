<p align="center">
  <img src="assets/banner.png" alt="PKBN Hero Banner" width="100%" />
</p>

<p align="center">
  <img src="assets/logo.png" alt="PKBN Logo" width="110" />
</p>

<h1 align="center">PKBN — Open-Source AI Control Plane for Unity &amp; Blender</h1>

<p align="center">
  <strong>v0.5.0</strong> &nbsp;•&nbsp;
  <strong>MIT License</strong> &nbsp;•&nbsp;
  <strong>Python 3.10+</strong> &nbsp;•&nbsp;
  <strong>Blender 5.3+ (Cycles OPTIX)</strong> &nbsp;•&nbsp;
  <strong>Unity 6+ (URP)</strong>
</p>

<p align="center">
  <a href="#-english">English</a> &nbsp;|&nbsp; <a href="#-tiếng-việt">Tiếng Việt</a>
</p>

> *Disclaimer: PKBN is an independent open-source project and is not affiliated with or endorsed by Unity Technologies or Blender Foundation.*

---

# 🇬🇧 English

## Overview
**PKBN** gives AI agents **hands** (safe CLI, zero-dependency MCP server, Unity bridge, Blender Fast-AgX instanced runtime) and **eyes/taste** (**`/gu`** personal aesthetic profiles).

Instead of forcing an AI to rewrite hundreds of lines of brittle `bpy` or Unity C# boilerplate every time, PKBN ships pre-baked templates, local CC0 asset caching, GPU instancing, declarative JSON scene specs, and strict git/folder guardrails.

## What It Does & Real Measured Benchmarks
All numbers below were measured on **RTX 3060 / Blender 5.3.0 OPTIX** and **Unity 6000.7.0f1** (no synthetic estimates):

| Benchmark | Raw / Baseline | **PKBN v0.2.0** | Difference |
| :--- | :---: | :---: | :---: |
| **Coastal House — AI Tokens (`chars/4`)** | `~1,701 tok` (`151` lines) | **`~227 tok`** (`coastal_spec.json`) | **`-86.7%` tokens** |
| **Coastal House — Geometry & Trees** | `1,320 tris` (balloon spheres) | **`23,112 tris`** (branching leaf cards) | **`17.5×` richer** |
| **Twilight Villa — Build Time** | `238.4 ms` (`bpy.ops`) | **`4.5 ms`** (`base.blend` + instancing) | **`53.0×` faster build** |
| **Twilight Villa — Total (Build + Render)** | `9.94 s` (`192 spp`, `12` bnc) | **`3.34 s`** (`Fast-AgX 48 spp`, `4` bnc) | **`3.0×` faster** |
| **Craftsman House — Total Same Scene** | `16.93 s` (`469` unique meshes) | **`3.93 s`** (`54` instanced meshes) | **`4.3×` faster** (`95.6%` similar) |
| **3 Medieval Houses (Bob 1.0.2 vs Unity C#)** | `170.4 ms` (Unity Editor) | **`14.0 ms`** (Bob native GLB) | **`12×` faster** (`-57%` tokens) |
| **Adding `/gu` Taste Layer** | `7.35 s` (`0 Gu`, flat plastic) | **`7.08 s`** (`minamikensei` profile) | **`0 ms` extra cost** |

## Core Features
- **`pkbn/`** — Python 3.10+ CLI & zero-dependency stdio **MCP server** (`pkbn mcp`).
- **`/gu` Skill (`skills/gu/SKILL.md` + `gu/`)** — Personal design taste profiles (`minamikensei`, `modern-nordic-timber`, `dark-fantasy-fog`, `warm-japandi-interior`). Type `/gu`, share your reference images/artworks/videos, and PKBN builds & optimizes your taste profile automatically.
- **Hybrid Workflow (`Code + Real Engine Assets`)** — Do **not** force AI to build complex 3D models, fluids, or VFX purely from raw code. Run `pkbn assets scan` to inventory real imported Unity assets (Prefabs, Materials, Textures/Flipbooks, ShaderGraphs, VFX Graphs, FBX/GLB) and combine them with lightweight C# code, object pooling, and JSON specs.
- **Inspection, Replay, Diff & Auto-Export (`v0.3–v0.5`)** — `pkbn inspect` (pure-Python GLB/JSON budget checker), `pkbn replay` (seeded deterministic state tests), `pkbn batch` (parallel headless runner), `pkbn diff` (image regression without flooding context), `pkbn export --watch` (auto-export `.blend` on Ctrl+S), and `pkbn doctor --fix`.
- **Upgraded Realistic Trees (`templates/coastal_archviz_runtime.py`)** — Replaces balloon icospheres with recursive branching trunks/limbs, double-sided leaf cards with subsurface translucency, layered conifer needle fronds, and vertical bark shading.
- **`templates/bake_gu_base.py`** — Pre-bakes `pkbn_gu_base.blend` (HDRI, 2K CC0 PBR materials, hidden glTF botanical templates, `Fast-AgX OPTIX`, `use_persistent_data = True`).
- **`com.pkbn.bridge/`** — Editor-only Unity UPM package (`PKBN.Bridge`) for batchmode `-executeMethod`, optional live loopback server (`127.0.0.1`), and custom `[PkbnCommand("...")]` kits.
- **`pkbn/assets.py`** — Local CC0 PolyHaven fetcher (`--kind hdri | texture | model`) cached in `~/.pkbn/assets/`.
- **Safety Guardrails (`pkbn.toml`)** — Strict `paths.protected` (read-only gameplay files) vs `paths.writable` (`Assets/_AI`, `Assets/_Greybox`, `Builds`) with pre-commit hook enforcement and `ai/...` branch discipline.

## Compatible AI Agents
PKBN works with **any agent that supports stdio MCP or CLI shell calls**:

| AI Agent / IDE | Integration | Status |
| :--- | :--- | :---: |
| **Claude Code** | `pkbn mcp` + `skills/gu/SKILL.md` + `CLAUDE.md` | ✅ Verified |
| **Google Antigravity** | `pkbn mcp` + `skills/gu/SKILL.md` + `GEMINI.md` | ✅ Verified |
| **Cursor / Windsurf** | Add `pkbn mcp` in MCP JSON config | ✅ Compatible |
| **Cline / Roo Code** | Add `pkbn mcp` in MCP settings | ✅ Compatible |
| **OpenAI Codex CLI** | Run `pkbn ...` CLI or register MCP | ✅ Compatible |
| **Gemini CLI** | Add `pkbn mcp` in `settings.json` | ✅ Compatible |
| **Continue / Zed / Any MCP Host** | Standard stdio JSON-RPC (`pkbn mcp`) | ✅ Compatible |

## Quick Start
```bash
git clone https://github.com/MinamiKensei/pkbn.git
cd pkbn
pip install -e ".[dev]"
pytest -q          # 8 passed

pkbn spec
pkbn doctor
pkbn taste presets
pkbn taste use minamikensei
```

### Connect via MCP (`pkbn mcp`)
```json
{
  "mcpServers": {
    "pkbn": {
      "command": "pkbn",
      "args": ["mcp", "--project", "/path/to/your/UnityProject"]
    }
  }
}
```

### Install Unity Bridge (`com.pkbn.bridge`)
In Unity Editor: **Window → Package Manager → + → Add package from disk...** → pick `com.pkbn.bridge/package.json`.

### Open / Save Scenes in Blender (`.blend`) & Import into Unity (`.glb` / `.fbx`)
1. **Build & save a `.blend` + `.glb` from a declarative JSON spec** (using pre-baked `pkbn_gu_base.blend`):
   ```bash
   # One-time base cache (~0.5s)
   blender --background --python templates/bake_gu_base.py
   # Build coastal house with upgraded realistic trees + Fast-AgX
   blender --background pkbn_gu_base.blend --python templates/coastal_archviz_runtime.py -- gu
   ```
   Open the saved `.blend` directly in **Blender 5.3+**, press **`Numpad 0`** for camera view, **`Z` → `Rendered`** for live Cycles viewport preview, or **`F12`** for final render.
2. **Export to Unity:** Choose **File → Export → glTF 2.0 (.glb)** or run **`pkbn export scene.blend --format both --out Assets/_AI/Buildings`** (auto-bakes procedural colors so Unity imports full color immediately; supports `glb | fbx | both`). For simple hard-surface props/houses, export `.glb` directly via **Bob 1.0.2** (after `bob eval --json`).
3. **Drop into the writable folder** (never `protected` folders): `Assets/_AI/Buildings/` or `Assets/_AI/Props/`.
4. **Importer:** Unity reads `.fbx` natively. For `.glb`, install **UniGLTF** (`com.vrmc.gltf`) or **glTFast**. Drag the imported prefab into your Scene, verify `1:1` scale (`1, 1, 1`), and add `BoxCollider` / `MeshCollider` for floors, walls, and stairs.

## Important Notes & Honest Tradeoffs
- **GPU Rendering Reality:** On the exact same scene, same samples, and same shader complexity inside Blender Cycles, GPU render speed is roughly `1×`. PKBN's `3×–4.3×` speedup comes from **pre-baked `base.blend`**, **eliminating `bpy.ops` loops (`53×` build speedup)**, **GPU instancing (`-88%` unique meshes)**, and **`Fast-AgX` (`48 spp` + OPTIX denoiser + `4` bounces)**.
- **Token Savings:** Writing a full Python `bpy` script saves only `~8%` tokens. Huge savings (**`-86.7%`**) come from **declarative JSON specs** (`templates/specs/*.json`).
- **Unity Safety:** Always run AI changes on a git branch `ai/...`. Protected folders (`Assets/Game/Gameplay`, `Assets/Game/Monsters`, `Assets/Game/Characters`) are read-only; AI writes proposals to `Docs/AI_DeXuat.md`.
- **Bob & TsubuNova:** Use **Bob** for static hard-surface GLB props; keep rigged characters, creatures, and hero skeletal trees in Blender. Use **Particle System** (not VFX Graph) for low-spec GPU targets.

---

# 🇻🇳 Tiếng Việt

## Giới thiệu
**PKBN** là bộ công cụ mã nguồn mở (giấy phép **MIT**) giúp AI agent có cả **"đôi tay"** (CLI gọn, MCP server không phụ thuộc ngoài, cầu nối Unity `com.pkbn.bridge`, runtime Blender `Fast-AgX` instancing) lẫn **"con mắt thẩm mỹ"** (**`/gu`** — hồ sơ gu thiết kế cá nhân cho từng người dùng).

Thay vì để AI mỗi lần lại phải viết lại hàng trăm dòng `bpy` hoặc C# Unity rườm rà, PKBN đóng gói sẵn template, cache tài nguyên CC0 PolyHaven cục bộ, GPU instancing, file đặc tả JSON siêu gọn và ranh giới quyền git an toàn.

## Công dụng & Số liệu đo thực tế
Mọi con số đều đo thật trên **RTX 3060 / Blender 5.3.0 OPTIX** và **Unity 6000.7.0f1**:

| Bài đo | Bản thường / Gốc | **PKBN v0.2.0** | Chênh lệch thật |
| :--- | :---: | :---: | :---: |
| **Nhà ven biển — Token AI (`chars/4`)** | `~1,701 tok` (`151` dòng) | **`~227 tok`** (`coastal_spec.json`) | **Giảm `-86.7%` token** |
| **Nhà ven biển — Cây & độ chi tiết** | `1,320 tris` (bóng icosphere) | **`23,112 tris`** (cành/lá thật) | **Chi tiết gấp `17.5×`** |
| **Biệt thự hoàng hôn — Build time** | `238.4 ms` (`bpy.ops`) | **`4.5 ms`** (`base.blend` + instancing) | **Nhanh gấp `53.0×`** |
| **Biệt thự hoàng hôn — Tổng thời gian** | `9.94 s` (`192 spp`, `12` bnc) | **`3.34 s`** (`Fast-AgX 48 spp`, `4` bnc) | **Nhanh gấp `3.0×`** |
| **Nhà Craftsman — Cùng 1 cảnh `527K tris`** | `16.93 s` (`469` mesh riêng) | **`3.93 s`** (`54` mesh instanced) | **Nhanh gấp `4.3×`** (giống `95.6%`) |
| **3 nhà trung cổ (Bob 1.0.2 vs Unity C#)** | `170.4 ms` (Unity Editor) | **`14.0 ms`** (Bob xuất GLB) | **Nhanh gấp `12×`** (`-57%` token) |
| **Thêm lớp `/gu` thẩm mỹ** | `7.35 s` (`0 Gu`, phẳng nhựa) | **`7.08 s`** (`minamikensei`) | **Tốn `0 ms` thêm** |

## Các tính năng chính
- **`pkbn/`:** CLI Python 3.10+ & MCP server chuẩn `stdio` (`pkbn mcp`).
- **Lệnh `/gu` (`skills/gu/SKILL.md` + `gu/`):** Gõ `/gu`, AI tự hỏi *"Hãy đưa cho tôi hình ảnh, tác phẩm, video mà các bạn muốn tôi phân tích để biến nó thành gu thiết kế của bạn"*, phân tích 6 yếu tố (AgX, ánh sáng, vật liệu, cây cối, góc máy, chống "mùi AI"), lưu profile `~/.pkbn/gu/*.json` và tự động tối ưu.
- **Cây thực tế cho `gu`:** Thân cong đệ quy, cành cấp 1–2–3, lá đơn 2 mặt có subsurface translucency, cây thông phân tầng kim thông, vỏ cây dọc (bỏ hẳn bóng tròn icosphere).
- **Pre-bake `pkbn_gu_base.blend`:** Lưu sẵn HDRI, PBR 2K, cây glTF ẩn, `Fast-AgX OPTIX`, `use_persistent_data = True`.
- **Unity Bridge (`com.pkbn.bridge`):** Hỗ trợ batchmode `-executeMethod` và chế độ live loopback (`127.0.0.1`), phân quyền rõ `protected` vs `writable`.
- **Cache CC0 PolyHaven (`pkbn assets fetch`):** Tải 1 lần dùng mãi (`hdri | texture | model`).

## Tương thích với AI Agents nào?
Tương thích với **mọi agent hỗ trợ MCP `stdio` hoặc chạy lệnh terminal (CLI)**:
- **Đã kiểm chứng thực tế:** **Claude Code**, **Google Antigravity**
- **Tương thích chuẩn MCP / CLI:** **Cursor**, **Windsurf**, **Cline / Roo Code**, **OpenAI Codex CLI**, **Gemini CLI**, **Continue**, **Zed**

## Mở / lưu scene trong Blender (`.blend`) & đưa vào Unity (`.glb` / `.fbx`)
1. **Tạo cache 1 lần & build scene từ JSON spec:**
   ```bash
   # Đóng gói cache base.blend 1 lần (~0.5s)
   blender --background --python templates/bake_gu_base.py
   # Dựng nhà gỗ ven biển kèm cây thực tế + Fast-AgX
   blender --background pkbn_gu_base.blend --python templates/coastal_archviz_runtime.py -- gu
   ```
   Mở file `.blend` trong **Blender 5.3+**, bấm **`Numpad 0`** để về đúng góc camera, **`Z` → `Rendered`** để xem ánh sáng/vật liệu trực tiếp, hoặc **`F12`** để render ảnh cuối.
2. **Xuất sang Unity:** Vào **File → Export → glTF 2.0 (.glb)** hoặc chạy **`pkbn export scene.blend --format both --out Assets/_AI/Buildings`** (tự phẳng hóa màu procedural để vào Unity có màu luôn; chọn `glb | fbx | both`). Với đạo cụ/nhà khối cứng đơn giản, xuất `.glb` trực tiếp bằng **Bob 1.0.2** (đã qua `bob eval --json`).
3. **Thả vào thư mục AI được ghi** (không thả vào vùng `protected`): `Assets/_AI/Buildings/` hoặc `Assets/_AI/Props/`.
4. **Nhập vào Unity:** `.fbx` Unity đọc gốc; với `.glb` dùng **UniGLTF** (`com.vrmc.gltf`) hoặc **glTFast**. Kéo vào Scene, kiểm tra tỉ lệ `1:1` (`Scale = 1, 1, 1`) rồi gắn `BoxCollider` / `MeshCollider` cho sàn, tường, bậc thang.

## Lưu ý quan trọng (Trung thực & An toàn)
1. **Không thổi phồng tốc độ GPU:** Nếu render cùng 1 cảnh, cùng 1 số samples, cùng node phức tạp trên Cycles thì GPU chỉ chạy `~1×`. Tốc độ **`3× – 4.3×`** (và **`53×`** khâu build) đến từ việc **bỏ `bpy.ops`, dùng `base.blend` + GPU instancing + `Fast-AgX 48 spp` OPTIX**.
2. **Tiết kiệm token tối đa:** Viết script Python đầy đủ chỉ giảm `~8%`. Muốn giảm **`-86.7%`**, hãy để AI xuất **file spec JSON gọn** (`templates/specs/*.json`).
3. **An toàn cho project Unity thật:** Luôn làm việc trên nhánh git **`ai/...`**. Không bao giờ để AI sửa trực tiếp thư mục gameplay gốc (`paths.protected`) — chỉ ghi đề xuất vào `Docs/AI_DeXuat.md`.
4. **Phân vai công cụ:** Prop tĩnh cứng dùng **Bob** (GLB); nhân vật/quái/cây có xương làm bằng **Blender**; hiệu ứng cho máy yếu (GTX 1060 / UHD 620) ưu tiên **Particle System** thay vì VFX Graph.

---

## Credits & License
- Designed to complement [MCP for Unity (CoplayDev, MIT)](https://github.com/CoplayDev/unity-mcp), **Bob** (native GLB prop builder), **PolyHaven** (CC0 assets), and **TsubuNova** (URP VFX).
- Licensed under **MIT** — see [LICENSE](LICENSE).
