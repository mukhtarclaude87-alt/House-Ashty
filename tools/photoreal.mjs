#!/usr/bin/env node
// Фотореализм: кадр из 3D-модели → фотореалистичная картинка (Google Gemini, image-to-image).
// Геометрия берётся из кадра модели, ИИ меняет только материалы, свет и окружение.
//
//   node tools/photoreal.mjs renders/facade-house-summer-1130.png
//   node tools/photoreal.mjs renders/*.png --variants 2 --extra "золотой час, лёгкий туман в долине"
//   node tools/photoreal.mjs --text "интерьер кухни-гостиной: дуб, камин, панорамные окна на реку"
//
// Ключ: переменная GEMINI_API_KEY или сетевой секрет окружения для generativelanguage.googleapis.com
// (заголовок x-goog-api-key). В облачной сессии запускать с NODE_USE_ENV_PROXY=1.
// Модель: GEMINI_IMAGE_MODEL (по умолчанию gemini-2.5-flash-image).

import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  if (i < 0) return def;
  const v = args[i + 1];
  args.splice(i, 2);
  return v;
};
const extra = opt('extra', '');
const text = opt('text', '');
const variants = +opt('variants', 1);
const outDir = path.resolve(opt('out', 'renders/photo'));
const model = process.env.GEMINI_IMAGE_MODEL || 'gemini-2.5-flash-image';
const key = process.env.GEMINI_API_KEY || 'proxy-injected';
const inputs = args.filter((a) => !a.startsWith('--'));

const SCENE = `Место: горное село Ашты, Дагестан, высота около 1600 м, склон над рекой,
вокруг горы Кавказа, местные породы деревьев (орех, абрикос, яблоня, клён).
Дом: одноэтажный каркасный, двускатная кровля 25° из тёмного фальцевого металла
с солнечными панелями, фасад — светлая вертикальная доска и лиственница на фронтоне,
панорамные окна в тёмных рамах, терраса из лиственницы на сваях с перилами.`;

const KEEP = `Это кадр из 3D-модели архитектурного проекта. Сделай из него реалистичную
архитектурную фотографию. СТРОГО сохрани: ракурс камеры, положение, форму и размеры зданий,
кровли, окон, дверей, террасы, лестниц, рельеф и расположение деревьев. Не добавляй
и не убирай постройки, этажи, окна. Меняй только качество материалов, свет, небо,
траву, текстуру земли и камня, глубину резкости. Без людей, текста и водяных знаков.`;

async function generate(parts) {
  const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-goog-api-key': key },
    body: JSON.stringify({
      contents: [{ role: 'user', parts }],
      generationConfig: { responseModalities: ['IMAGE', 'TEXT'] },
    }),
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(`${res.status}: ${body?.error?.message || JSON.stringify(body).slice(0, 300)}`);
  const imgs = (body.candidates?.[0]?.content?.parts || [])
    .map((p) => p.inlineData || p.inline_data)
    .filter(Boolean);
  if (!imgs.length) throw new Error('Модель не вернула картинку: ' + JSON.stringify(body).slice(0, 300));
  return imgs.map((d) => Buffer.from(d.data, 'base64'));
}

const save = (name, buf) => {
  fs.mkdirSync(outDir, { recursive: true });
  const file = path.join(outDir, name);
  fs.writeFileSync(file, buf);
  console.log('✓', path.relative(process.cwd(), file));
};

(async () => {
  if (!inputs.length && !text) {
    console.error('Укажи кадры из модели (renders/*.png) или --text "описание"');
    process.exit(2);
  }
  if (text) {
    for (let v = 1; v <= variants; v++) {
      const [img] = await generate([{ text: `${SCENE}\n${text}\n${extra}\nФотореалистично, без текста.` }]);
      save(`text-${Date.now()}-${v}.png`, img);
    }
  }
  for (const file of inputs) {
    const season = /winter/.test(file) ? 'Зима: снег на земле и кровле, голые лиственные деревья.'
      : /spring/.test(file) ? 'Весна: цветут абрикосы, свежая трава.' : 'Лето: сочная трава, ясное небо.';
    const data = fs.readFileSync(file).toString('base64');
    for (let v = 1; v <= variants; v++) {
      const [img] = await generate([
        { text: `${KEEP}\n${SCENE}\n${season}\n${extra}` },
        { inlineData: { mimeType: 'image/png', data } },
      ]);
      save(`${path.basename(file, '.png')}-photo${variants > 1 ? '-' + v : ''}.png`, img);
    }
  }
})().catch((e) => {
  console.error('Ошибка:', e.message);
  process.exit(1);
});
