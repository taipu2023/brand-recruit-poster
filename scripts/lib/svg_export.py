"""HTML → SVG 导出（Canva 式：浏览器排版，脚本只做矢量化）。

原理：
  1. 浏览器已经完成了自动排版，每个元素的最终几何都在 getBoundingClientRect() 里
  2. 注入的序列化脚本按 DOM 顺序遍历，把每个元素翻译成 SVG 图元：
       背景 / 圆角  → <rect rx> 或 <path>（四角半径不同）
       边框         → 细 <rect>；圆角容器用 stroke 描边
       文字         → 逐行 <text>（用 Range 逐字符测行盒，保留真实换行位置）
       图片         → <image>（构建 HTML 时已内联为 data URI）
  3. 结果 base64 塞进 <pre>，用 chrome --dump-dom 取回

产物是**真矢量**：文字仍是 <text>，可在 Figma / Illustrator / Inkscape 里改字改色。
代价：字体不随 SVG 内嵌，对方机器需装同名字体（Noto / Inter / Playfair）。
"""
from __future__ import annotations

import base64
import mimetypes
import re
from pathlib import Path

from . import chrome as chrome_lib

SERIALIZE_JS = r"""
<script>
window.addEventListener('load', () => {
  setTimeout(() => {
    try {
      const poster = document.querySelector('.poster');
      if (!poster) throw new Error('no .poster');
      const PR = poster.getBoundingClientRect();
      const W = Math.round(PR.width), H = Math.round(PR.height);
      const out = [], defs = [];
      let uid = 0;
      const cv = document.createElement('canvas').getContext('2d');
      const r2 = v => Math.round(v * 100) / 100;
      const esc = s => String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
      const blank = c => !c || c === 'transparent' || c === 'rgba(0, 0, 0, 0)';

      function radii(cs, w, h) {
        const m = Math.min(w, h) / 2;
        return ['borderTopLeftRadius','borderTopRightRadius','borderBottomRightRadius','borderBottomLeftRadius']
          .map(k => Math.min(parseFloat(cs[k]) || 0, m));
      }
      function geom(x, y, w, h, r) {
        const [tl, tr, br, bl] = r;
        if (!tl && !tr && !br && !bl) {
          return `<rect x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(h)}"`;
        }
        if (tl === tr && tr === br && br === bl) {
          return `<rect x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(h)}" rx="${r2(tl)}"`;
        }
        const d = `M${r2(x+tl)},${r2(y)} H${r2(x+w-tr)} A${r2(tr)},${r2(tr)} 0 0 1 ${r2(x+w)},${r2(y+tr)} `
                + `V${r2(y+h-br)} A${r2(br)},${r2(br)} 0 0 1 ${r2(x+w-br)},${r2(y+h)} `
                + `H${r2(x+bl)} A${r2(bl)},${r2(bl)} 0 0 1 ${r2(x)},${r2(y+h-bl)} `
                + `V${r2(y+tl)} A${r2(tl)},${r2(tl)} 0 0 1 ${r2(x+tl)},${r2(y)} Z`;
        return `<path d="${d}"`;
      }

      function gradient(bgImage, id) {
        const m = bgImage.match(/linear-gradient\(([^)]*(?:\([^)]*\)[^)]*)*)\)/);
        if (!m) return null;
        const parts = m[1].split(/,(?![^(]*\))/).map(s => s.trim());
        let ang = 180;
        if (/^-?[\d.]+deg$/.test(parts[0])) { ang = parseFloat(parts[0]); parts.shift(); }
        else if (parts[0] && parts[0].startsWith('to ')) { parts.shift(); }
        const rad = (ang - 90) * Math.PI / 180;
        const dx = Math.sin(rad), dy = -Math.cos(rad);
        const stops = parts.map((p, i) => {
          const mm = p.match(/^(.*?)(?:\s+(-?[\d.]+)%?)?$/);
          const col = (mm && mm[1].trim()) || '#000';
          const off = (mm && mm[2] !== undefined) ? parseFloat(mm[2]) / 100 : i / Math.max(parts.length - 1, 1);
          return `<stop offset="${r2(off*100)}%" stop-color="${col}"/>`;
        }).join('');
        defs.push(`<linearGradient id="${id}" x1="${r2(0.5-dx/2)}" y1="${r2(0.5-dy/2)}" x2="${r2(0.5+dx/2)}" y2="${r2(0.5+dy/2)}">${stops}</linearGradient>`);
        return `url(#${id})`;
      }

      function emitText(node, parent) {
        const cs = getComputedStyle(parent);
        if (cs.visibility === 'hidden') return;
        const text = node.nodeValue;
        if (!text || !text.trim()) return;
        const range = document.createRange();
        const lines = [];
        let cur = null;
        for (let i = 0; i < text.length; i++) {
          range.setStart(node, i); range.setEnd(node, i + 1);
          const rs = range.getClientRects();
          if (!rs.length) continue;
          const rc = rs[0];
          if (!cur || Math.abs(rc.top - cur.top) > 2) {
            cur = { top: rc.top, left: rc.left, right: rc.right, start: i, end: i + 1 };
            lines.push(cur);
          } else {
            cur.end = i + 1;
            cur.left = Math.min(cur.left, rc.left);
            cur.right = Math.max(cur.right, rc.right);
          }
        }
        if (!lines.length) return;
        const fs = parseFloat(cs.fontSize) || 16;
        cv.font = `${cs.fontStyle} ${cs.fontWeight} ${fs}px ${cs.fontFamily}`;
        const met = cv.measureText('Hg');
        const asc = met.fontBoundingBoxAscent || fs * 0.8;
        const tt = cs.textTransform;
        for (const ln of lines) {
          let s = text.slice(ln.start, ln.end).replace(/\s+$/, '');
          if (!s.trim()) continue;
          if (tt === 'uppercase') s = s.toUpperCase();
          else if (tt === 'lowercase') s = s.toLowerCase();
          else if (tt === 'capitalize') s = s.replace(/\b\w/g, c => c.toUpperCase());
          const x = ln.left - PR.left, y = ln.top - PR.top + asc;
          const ls = (cs.letterSpacing && cs.letterSpacing !== 'normal')
            ? ` letter-spacing="${r2(parseFloat(cs.letterSpacing) || 0)}"` : '';
          const st = cs.fontStyle !== 'normal' ? ` font-style="${cs.fontStyle}"` : '';
          out.push(`<text x="${r2(x)}" y="${r2(y)}" font-family="${esc(cs.fontFamily)}" font-size="${r2(fs)}" `
                 + `font-weight="${cs.fontWeight}"${st} fill="${cs.color}"${ls} xml:space="preserve">${esc(s)}</text>`);
          if (cs.textDecorationLine && cs.textDecorationLine.indexOf('underline') >= 0) {
            out.push(`<line x1="${r2(x)}" y1="${r2(y+2)}" x2="${r2(ln.right-PR.left)}" y2="${r2(y+2)}" stroke="${cs.color}" stroke-width="1"/>`);
          }
        }
      }

      function walk(el) {
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return;
        if (parseFloat(cs.opacity) === 0) return;
        const r = el.getBoundingClientRect();
        const x = r.left - PR.left, y = r.top - PR.top, w = r.width, h = r.height;

        if (w > 0 && h > 0) {
          const rad = radii(cs, w, h);
          if (!blank(cs.backgroundColor)) {
            out.push(geom(x, y, w, h, rad) + ` fill="${cs.backgroundColor}"/>`);
          }
          const bi = cs.backgroundImage;
          if (bi && bi !== 'none' && bi.indexOf('linear-gradient') >= 0) {
            const g = gradient(bi, 'g' + (uid++));
            if (g) out.push(geom(x, y, w, h, rad) + ` fill="${g}"/>`);
          }
          const bt = parseFloat(cs.borderTopWidth) || 0, br = parseFloat(cs.borderRightWidth) || 0;
          const bb = parseFloat(cs.borderBottomWidth) || 0, bl = parseFloat(cs.borderLeftWidth) || 0;
          const uniform = bt === br && br === bb && bb === bl && bt > 0;
          if (uniform && rad.some(v => v > 0)) {
            out.push(geom(x + bt/2, y + bt/2, w - bt, h - bt, rad.map(v => Math.max(v - bt/2, 0)))
              + ` fill="none" stroke="${cs.borderTopColor}" stroke-width="${r2(bt)}"/>`);
          } else {
            if (bt > 0) out.push(`<rect x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(bt)}" fill="${cs.borderTopColor}"/>`);
            if (br > 0) out.push(`<rect x="${r2(x+w-br)}" y="${r2(y)}" width="${r2(br)}" height="${r2(h)}" fill="${cs.borderRightColor}"/>`);
            if (bb > 0) out.push(`<rect x="${r2(x)}" y="${r2(y+h-bb)}" width="${r2(w)}" height="${r2(bb)}" fill="${cs.borderBottomColor}"/>`);
            if (bl > 0) out.push(`<rect x="${r2(x)}" y="${r2(y)}" width="${r2(bl)}" height="${r2(h)}" fill="${cs.borderLeftColor}"/>`);
          }
          if (el.tagName === 'IMG') {
            const href = el.currentSrc || el.src || '';
            const par = cs.objectFit === 'cover' ? 'xMidYMid slice' : 'xMidYMid meet';
            if (rad.some(v => v > 0)) {
              const id = 'clip' + (uid++);
              defs.push(`<clipPath id="${id}">${geom(x, y, w, h, rad)}/></clipPath>`);
              out.push(`<image href="${esc(href)}" x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(h)}" `
                     + `preserveAspectRatio="${par}" clip-path="url(#${id})"/>`);
            } else {
              out.push(`<image href="${esc(href)}" x="${r2(x)}" y="${r2(y)}" width="${r2(w)}" height="${r2(h)}" `
                     + `preserveAspectRatio="${par}"/>`);
            }
            return;
          }
        }

        for (const node of el.childNodes) {
          if (node.nodeType === 3) emitText(node, el);
          else if (node.nodeType === 1) walk(node);
        }
      }

      walk(poster);

      const fontCss = Array.from(document.querySelectorAll('link[rel=stylesheet]'))
        .map(l => l.href).filter(h => h && h.indexOf('fonts.googleapis.com') >= 0)
        .map(h => `@import url("${h}");`).join('\n');
      const svg = `<?xml version="1.0" encoding="UTF-8"?>\n`
        + `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" `
        + `width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">\n`
        + `<style><![CDATA[${fontCss}]]></style>\n`
        + `<defs>${defs.join('')}</defs>\n`
        + `<rect width="${W}" height="${H}" fill="${getComputedStyle(poster).backgroundColor}"/>\n`
        + out.join('\n') + `\n</svg>\n`;

      const pre = document.createElement('pre');
      pre.id = '__SVG__';
      pre.textContent = btoa(unescape(encodeURIComponent(svg)));
      document.body.appendChild(pre);
    } catch (e) {
      const pre = document.createElement('pre');
      pre.id = '__SVG_ERR__';
      pre.textContent = String(e && e.stack || e);
      document.body.appendChild(pre);
    }
  }, 1200);
});
</script>
"""

_SVG_RE = re.compile(r'<pre id="__SVG__">(.*?)</pre>', re.S)
_ERR_RE = re.compile(r'<pre id="__SVG_ERR__">(.*?)</pre>', re.S)

_SRC_RE = re.compile(r'(src=")([^"]+)(")')


def inline_assets(html: str) -> str:
    """把本地图片路径内联成 data URI。

    两个原因：
      1. SVG 序列化时 <image href> 必须是自包含的，file:// 路径在别的机器上打不开
      2. 避免 canvas / 跨源污染，且导出的 HTML 单文件可分享
    """
    def repl(m):
        path = m.group(2)
        if path.startswith("data:") or path.startswith("http"):
            return m.group(0)
        p = Path(path.replace("file://", ""))
        if not p.exists():
            return m.group(0)
        mime = mimetypes.guess_type(str(p))[0] or "image/png"
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        return f'{m.group(1)}data:{mime};base64,{b64}{m.group(3)}'

    return _SRC_RE.sub(repl, html)


def export_svg(html_path: Path, svg_path: Path, size: str = "1080,1440") -> tuple[bool, str]:
    """把已排好版的 HTML 导出成 SVG。返回 (是否成功, 信息)。"""
    html = html_path.read_text(encoding="utf-8")
    html = chrome_lib.inject_script(html, SERIALIZE_JS)
    tmp = html_path.with_suffix(".svgprobe.html")
    tmp.write_text(html, encoding="utf-8")
    try:
        dom = chrome_lib.dump_dom(tmp, size=size)
    finally:
        tmp.unlink(missing_ok=True)

    err = _ERR_RE.search(dom)
    if err:
        return False, f"序列化失败: {err.group(1)[:200]}"

    m = _SVG_RE.search(dom)
    if not m:
        return False, "未取到 SVG（Chrome 未返回数据）"

    try:
        svg = base64.b64decode(m.group(1)).decode("utf-8")
    except Exception as ex:  # noqa: BLE001
        return False, f"SVG 解码失败: {ex}"

    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg, encoding="utf-8")
    return True, f"{svg_path.name} ({svg_path.stat().st_size // 1024}KB)"
