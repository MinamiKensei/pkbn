# PKBN Visual Taste ("Gu") Handbook

> Analysis of 11 curated reference images + 7 art-direction sources (`ArtStation Lighting`, `80.lv Middle Eastern Market`, `FRAMED Hall of Framed`, `ArtStation Real-Time 3D Environment`, `Marvel's Wolverine Art Blast 2026`).
> This guide backs the default open-source taste profiles in `gu/profiles/`. Every PKBN user can fork or create their own profile with `pkbn taste init <name>`.

---

## 1. Core Principles Across All References

1. **Lighting is the art of subtraction** *(80.lv — Wendao, Middle Eastern Market)*
   - Never flood a scene with uniform light. Restraint gives shadows emotional weight and separates focal architecture from background clutter.
   - Assign clear roles: **Directional** (key angle & crisp shadows) · **Rect/Area** (soft contextual fill) · **Spot/Point** (selective punch onto focal subject, doorway, or lantern).
2. **One clear subject + intentional framing** *(FRAMED — Hall of Framed)*
   - A frame must answer *"what is the main subject?"* in under 1 second.
   - Do not put the hero subject in dead shadow while background elements glow brightly.
   - Use **foreground framing** (dark branches, archways, railing edges) + **Rule of Thirds** + **3 depth planes** (dark sharp FG → lit hero MG → hazy/foggy BG).
3. **Color temperature storytelling**
   - **Daylight / Modern exterior:** warm sunlit key (`#fff2d9`, `5000–5500K`) vs cool sky fill (`#cfe3ff`, `7000–8500K`).
   - **Night / Horror-fantasy (abandoned cottage mood):** 60–75% cool desaturated cyan-slate moonlight (`#243242`–`#46586B`) punctuated by **one warm amber practical lantern** (`#F29A42`, `2200–2700K`).
   - **Overcast / Misty morning:** soft diffused backlight through tree silhouettes, zero pure `#000000` shadows, muted sage/taupe/ochre patina.
4. **Grounded, tactile material contrast** *(Marvel's Wolverine Art Blast + modern architecture refs)*
   - Pair contrasting roughness & warmth: matte concrete (`R ≈ 0.78–0.88`) ↔ satin oiled timber (`R ≈ 0.55–0.66`) ↔ crisp clear glass (`R ≈ 0.02`, `IOR 1.50`) ↔ damp/specular puddles (`R ≈ 0.08–0.20`).
   - Break factory perfection with subtle **crevice dirt, moss, worn edges, rust patina, fallen leaves, and crooked posts**.
5. **Organic foliage — never lazy primitive cones or balls**
   - Stylized low-poly (`Jeremy Kool` style): visible branching trunks, **negative air gaps** between layered clusters, multi-tone olive/sage/ochre variation, paired with small rocks at base.
   - Realistic forest trail: dappled canopy light, edge wildflowers (yellow/violet clusters), damp mud vs dry gravel roughness breakup, fallen leaves & twigs.

---

## 2. Four Visual Pillars Extracted from the 11 Images

| Pillar | Reference Images | Signature Formula |
|---|---|---|
| **Modern Timber & Anthracite** | Images 1–2 | Matte anthracite frame `#32363B` + horizontal cedar `#B98452` + large clear glazing + cable railings + recessed ground LEDs + deep overhang shadows. |
| **Warm Japandi Interior** | Images 3–4 | Soft plaster/travertine `#DFD6C9` + oak cabinetry + terracotta accents + layered warm practical lamps (`2700K`) + sheer daylight curtains + curved furniture silhouettes. |
| **Organic Foliage & Trails** | Images 5–7 | Branching silhouettes with air gaps, olive/sage/ochre multi-tone leaves, winding pebble/mud trail, dappled light, clustered Big–Medium–Small base dressing. |
| **Cinematic Mood & Fog** | Images 8–11 | Same subject transforms dramatically between **blue moonlight + 1 amber lantern** (mystery/tension) and **pale misty dawn + foreground silhouette** (melancholic stillness). |

---

## 3. Customizing Your Own "Gu" (Open-Source Workflow)

Every user has different taste. PKBN resolves profiles in priority order:
1. `<project>/gu/<name>.json` — project-specific override
2. `~/.pkbn/gu/<name>.json` — personal global taste across all Unity projects
3. `<pkbn_repo>/gu/profiles/<name>.json` — built-in community presets

```bash
pkbn taste presets
pkbn taste show minamikensei
pkbn taste init my-style --from minamikensei
pkbn taste use my-style --global
pkbn taste check scene.pipe
```
