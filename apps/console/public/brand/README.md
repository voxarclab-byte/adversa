# Adversa brand pack

Source: adversa-logo-glitch.jpg (chosen glitch monogram). Vectors are hand-redrawn from measured
geometry (mark) and contour-traced (wordmark); regenerate with /workspace/redteam/brand-src/build.py.

Vectors: adversa-mark.svg (white, red #F0141E / cyan #22E5EA slivers as separate shapes),
adversa-mark-light.svg (black mark for light backgrounds), adversa-mark-simple.svg / adversa-mark-mono.svg
(small-size versions), adversa-logo.svg (transparent), adversa-logo-on-black.svg, adversa-logo-light.svg.

Icons: favicon.ico (16 mono, 32 simplified, 48 full), apple-touch-icon.png 180 (RGB), icon-192/512,
maskable-512 (mark inside 80% safe circle), android-adaptive-foreground/background 432
(mark within the 264 px safe circle), play-store-icon-512.png (32-bit RGBA, opaque),
ios-app-store-1024.png (RGB, no alpha), og-image.png 1200x630.

Suggested <head> tags (apps/console/index.html, not yet applied):
  <link rel="icon" href="/favicon.ico" sizes="48x48">
  <link rel="icon" href="/brand/adversa-mark.svg" type="image/svg+xml">
  <link rel="apple-touch-icon" href="/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <meta name="theme-color" content="#000000">
  <meta property="og:image" content="/brand/og-image.png">
