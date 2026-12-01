/*
 * 圆环渐变色 → 固件 ring_grad.h (纯函数, 不碰 DOM).
 *
 * 背景: 网页的「填充」渐变沿弧长连续插值; 固件引擎只认一张离散色表
 * `ringGrad70[]` (RING_GRAD_N 格)。以前这张表是示例工程里的固定
 * 青→蓝表, 网页导出不生成, 所以网页里设的红→蓝在导出物里找不到。
 *
 * 现在: 只要网页配了 `fillGrad`, 一键导出就按它采样出 ring_grad.h。
 *   · 分段时 N = 段数 (固件用段号当色号, 必须一 段一色);
 *   · 未分段时 N = 70 (固件按沿弧格号取色)。
 * 表数组名仍叫 ringGrad70 (固件 bsp_ring.c 里是这个名字; N 由宏控制)。
 * 用法: 覆盖固件 code/spi/ring_grad.h, 并保持 RING_ARC_GRAD=1。
 */
import { ringGradStops, ringGrad565 } from './ringrender.js'

export const RING_GRAD_DEFAULT_N = 70

export function ringGradCellCount(ring) {
  const n = ring && ring.segOn ? Math.round(Number(ring.segCount) || 90) : RING_GRAD_DEFAULT_N
  return Math.max(2, Math.min(180, n))
}

/** 把 [{p,c}] 渐变按 n 格采样成 RGB565 数组; 无效返回 null */
export function buildRingGradTable(grad, n = RING_GRAD_DEFAULT_N) {
  const stops = ringGradStops(grad)
  if (!stops) return null
  const count = Math.max(2, Math.min(180, Math.round(Number(n) || RING_GRAD_DEFAULT_N)))
  const out = []
  for (let i = 0; i < count; i++) {
    /* 用 i/(count-1): 第一格=0% 色, 最后一格=100% 色 (t=i/count 会永远取不到终点蓝) */
    out.push(ringGrad565(stops, count === 1 ? 0 : i / (count - 1), 0))
  }
  return out
}

const hx4 = (v) => '0x' + (v & 0xFFFF).toString(16).toUpperCase().padStart(4, '0')

/**
 * 生成 ring_grad.h 文本; 没有 fillGrad (或数据无效) 返回 ''.
 * @param {object} ring 圆环实例的 ring 配置 { fillGrad, segOn, segCount }
 * @param {object} opt { arrayName?:string }
 */
export function buildRingGradHeader(ring, opt = {}) {
  const grad = ring && ring.fillGrad
  const stops = ringGradStops(grad)
  if (!stops) return ''
  const n = ringGradCellCount(ring)
  const vals = buildRingGradTable(grad, n)
  if (!vals || !vals.length) return ''
  const name = String(opt.arrayName || 'ringGrad70')
  const first = vals[0], last = vals[vals.length - 1]
  const mode = ring.segOn ? `分段 ${n} 段, 每段一色 (色号 = 段号)` : `未分段, 沿弧 ${n} 格`
  const rows = []
  for (let i = 0; i < vals.length; i += 8) {
    rows.push('    ' + vals.slice(i, i + 8).map(hx4).join(', ') + ',')
  }
  return `/*
 * ring_grad.h —— 圆环沿弧渐变表 (由 MCU-LCD-Editer 从网页「填充」渐变导出)
 *
 * 来源: fillGrad  0% ${hx4(first)}  →  100% ${hx4(last)}
 * 格数: N = ${n} (${mode})
 * 索引: 分段时 = 段号 0..N-1; 未分段时 = 从弧起点起、顺时针走过的格号
 *
 * 用法: 覆盖固件 code/spi/ring_grad.h, 并保持 RING_ARC_GRAD = 1。
 * 只改这一张表就能改板端渐变颜色; ring_config.h 的 RING_ARC_FILL_DEF 仍是 0% 平色。
 */
#ifndef __RING_GRAD_H__
#define __RING_GRAD_H__

#include <stdint.h>

#define RING_GRAD_N  ${n}
static const uint16_t ${name}[RING_GRAD_N] = {
${rows.join('\n')}
};

#endif /* __RING_GRAD_H__ */
`
}
