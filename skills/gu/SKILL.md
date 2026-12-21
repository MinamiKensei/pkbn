---
name: gu
description: Triggers when the user invokes `/gu` or asks to analyze images, artworks, or videos to turn them into their personal PKBN design taste ("gu") profile and automatically optimize it.
---

# /gu — Personal Design Taste Profiler & Auto-Optimizer for PKBN

## Step 1 — Mandatory First Prompt
When the user enters `/gu` without attaching reference images/artworks/videos yet, **respond immediately with this exact sentence** (do not add extra boilerplate):

> Hãy đưa cho tôi hình ảnh, tác phẩm, video mà các bạn muốn tôi phân tích để biến nó thành gu thiết kế của bạn

Wait for the user to provide reference images, artworks, videos, or URLs.

## Step 2 — Deep Visual Analysis
Once the user provides references, analyze them across these 6 concrete dimensions:
1. **Color Transform & Mood:** AgX contrast look, exposure offset, warm/cool balance, sky/twilight/midday tone.
2. **Key Lighting & Shadows:** Sun elevation/azimuth, hardness/angle, practical LEDs/uplights, shadow storytelling (diagonal lawn shadows, dappled leaf shadows).
3. **Materials & Roughness:** Matte vs glossy discipline (avoid plastic default roughness), stone/cedar/wood/concrete/glass balance, AO crevice depth.
4. **Foliage & Organic Realism:** Never use low-poly balloon icospheres. Use recursive branching trunks/limbs, individual leaf cards with subsurface translucency, layered conifer needle fronds, vertical bark noise, and real CC0 glTF plants.
5. **Composition & Camera Optics:** Lens focal length, framing/breathing room, depth-of-field f-stop, horizon balance.
6. **Anti-AI Guardrails:** No neon grass, no blown highlights, no flat midday washes, no Z-fighting overlaps, no cluttered dead details.

## Step 3 — Save Personal `gu` Profile JSON
Save or update the user's personal profile at:
- `~/.pkbn/gu/<profile-name>.json` (personal override)
- Activate it via: `pkbn taste use <profile-name>`

Include clear fields for `lighting`, `color_management`, `materials`, `foliage`, `camera`, `render_profile`, and `avoid`.

## Step 4 — Auto-Optimize for PKBN
Immediately after saving the profile, automatically optimize the PKBN pipeline for that taste:
1. **Pre-bake / refresh base cache** (`pkbn_gu_base.blend`) with the new `gu` color management, HDRI/sky, PBR material library, and hidden CC0 glTF templates.
2. **Enforce GPU Instancing & zero `bpy.ops`** (`obj.data` shared pools + `bmesh`).
3. **Apply `Fast-AgX` render tuning** (`OPTIX`, `use_adaptive_sampling = True`, `adaptive_threshold = 0.04`, `max_bounces = 4–6`, `sample_clamp_indirect = 8.0`, `use_persistent_data = True`).
4. **Use compact declarative JSON scene specs** (cutting AI output tokens by `~80%+` vs writing raw `bpy` boilerplate).
5. **Verify visually** with a test render against the user's references and report exact measured `build_ms`, `render_ms`, `total_ms`, and token estimate.
