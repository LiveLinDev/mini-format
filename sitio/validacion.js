/* Spring adapted from Sakuga VFX by Justin Finkelman.
   https://github.com/finktheartist/sakuga-vfx/blob/58e1fae697fde98957d4bdad21e9ae8184bed7bf/core.js#L14-L17

   MIT License

   Copyright (c) 2026 Justin Finkelman

   Permission is hereby granted, free of charge, to any person obtaining a copy
   of this software and associated documentation files (the "Software"), to deal
   in the Software without restriction, including without limitation the rights
   to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
   copies of the Software, and to permit persons to whom the Software is
   furnished to do so, subject to the following conditions:

   The above copyright notice and this permission notice shall be included in all
   copies or substantial portions of the Software.

   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
   IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
   FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
   LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
   OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
   SOFTWARE. */
(() => {
  "use strict";

  class Spring {
    constructor(position, stiffness, damping) {
      this.position = this.target = position;
      this.velocity = 0;
      this.stiffness = stiffness;
      this.damping = damping;
    }

    step(seconds) {
      const steps = Math.ceil(seconds / 0.008);
      const interval = seconds / steps;
      for (let i = 0; i < steps; i++) {
        const force = -this.stiffness * (this.position - this.target) - this.damping * this.velocity;
        this.velocity += force * interval;
        this.position += this.velocity * interval;
      }
      return this.position;
    }
  }

  const control = document.querySelector(".val-native-compare");
  const indicator = control?.querySelector(".val-native-selection");
  if (!indicator?.animate) return;

  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const output = control.querySelector("#nativo-salida");
  let selected = Number(output.checked);
  let animation;

  control.addEventListener("change", (event) => {
    if (event.target.name !== "medida-nativa") return;
    const next = Number(output.checked);
    if (next === selected) return;

    let from = selected;
    if (animation?.playState === "running") {
      const style = getComputedStyle(indicator);
      from = new DOMMatrixReadOnly(style.transform).m41 / parseFloat(style.width);
    }
    selected = next;
    animation?.cancel();
    if (reducedMotion.matches) return;

    const spring = new Spring(from, 320, 23);
    spring.target = next;
    const duration = 380;
    const samples = 24;
    const interval = duration / (samples * 1000);
    const frames = [{ transform: `translateX(${from * 100}%)` }];
    for (let i = 1; i < samples; i++) {
      const x = spring.step(interval);
      const stretch = 1 + Math.min(0.045, Math.abs(spring.velocity) * 0.004);
      frames.push({ transform: `translateX(${x * 100}%) scaleX(${stretch})` });
    }
    frames.push({ transform: `translateX(${next * 100}%)` });
    animation = indicator.animate(frames, { duration });
  });

  reducedMotion.addEventListener?.("change", (event) => {
    if (event.matches) animation?.cancel();
  });
})();
