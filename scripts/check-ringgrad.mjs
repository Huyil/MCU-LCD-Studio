/*
 * 圆环渐变表 ring_grad.h 自检 (零依赖: node scripts/check-ringgrad.mjs)
 *
 * 覆盖:
 *   1) 填充渐变采样: 首格 = 0% 色, 末格 = 100% 色
 *   2) 分段时 N = 段数; 未分段 N = 70
 *   3) 生成的头文件: 保护宏 / RING_GRAD_N / 数组 / 首末颜色
 *   4) 没有 fillGrad 时不生成 (不破坏固件原有平色)
 */
import { buildRingGradHeader, buildRingGradTable, ringGradCellCount } from '../src/ringgrad.js'

let fails = 0
const ok = (name, cond, extra = '') => {
  console.log(`${cond ? 'PASS' : 'FAIL'}  ${name}${extra ? ' — ' + extra : ''}`)
  if (!cond) fails++
}

const grad = [{ p: 0, c: 0xF800 }, { p: 100, c: 0x001F }]   // 红 → 蓝
const t5 = buildRingGradTable(grad, 5)
ok('渐变采样: 5 格首红末蓝, 每格 RGB565',
   t5.length === 5 && t5[0] === 0xF800 && t5[4] === 0x001F &&
   t5.every(v => Number.isInteger(v) && v >= 0 && v <= 0xFFFF),
   t5.map(v => '0x' + v.toString(16)).join(','))

ok('格数: 未分段 = 70; 分段 = 段数 (夹 2..180)',
   ringGradCellCount({ segOn: false }) === 70 &&
   ringGradCellCount({ segOn: true, segCount: 40 }) === 40 &&
   ringGradCellCount({ segOn: true, segCount: 200 }) === 180)

const hSeg = buildRingGradHeader({ fillGrad: grad, segOn: true, segCount: 40 })
ok('分段 40: ring_grad.h 的 RING_GRAD_N = 40, 首末色正确',
   hSeg.includes('#define RING_GRAD_N  40') &&
   /static const uint16_t ringGrad70\[RING_GRAD_N\]/.test(hSeg) &&
   /0xF800/.test(hSeg) && /0x001F/.test(hSeg) &&
   hSeg.includes('#ifndef __RING_GRAD_H__') && hSeg.includes('#endif /* __RING_GRAD_H__ */'))

const hFull = buildRingGradHeader({ fillGrad: grad, segOn: false })
ok('未分段: N = 70 (固件沿弧格号取色)',
   hFull.includes('#define RING_GRAD_N  70') &&
   (hFull.match(/0x[0-9A-F]{4},/g) || []).length >= 70)

ok('没有 fillGrad → 不生成 ring_grad.h (保持固件原表/平色)',
   buildRingGradHeader({ fillGrad: null, segOn: true, segCount: 40 }) === '' &&
   buildRingGradHeader({}) === '')

console.log(fails ? `\n${fails} 项失败` : '\n全部通过')
process.exit(fails ? 1 : 0)
