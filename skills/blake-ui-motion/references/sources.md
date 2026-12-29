# 专业参考索引

2026-12-29 联网检索并核对下列官方公开页面。它们是研究入口，不是素材授权或固定风格指令；以下为独立提炼与适用建议，而非复制原文。每个项目仅选择最相关 1–3 个来源、核验可访问性和状态；离线时按本地规则工作，未读取受限页面时标明限制，绝不假造阅读或购买付费内容。不得复制项目资产、商业标识、付费图形、专有代码、真实用户资料。

## 设计规范与产品实例

| 来源 | 原则与场景 | 常见误用 |
|---|---|---|
| Apple HIG [Layout](https://developer.apple.com/design/human-interface-guidelines/layout) / [Motion](https://developer.apple.com/design/human-interface-guidelines/motion?changes=l_1) | 参考熟悉的平台布局/安全区域与真实输入方式；高频轻反馈，空间过渡有因果。适用于移动原生感、记录工具及详情 | 照搬系统材质、仅凭模糊图标、给高频操作复杂特效 |
| Material 3 [Canonical layouts](https://m3.material.io/foundations/layout/canonical-layouts) / [Motion](https://m3.material.io/styles/motion/overview/how-it-works) | 以设备空间选择主从/列表/信息流；区分空间移动与不需过冲的视觉效果，按弹簧响应手势 | 所有页面固定同列、把品牌强表达机械套入高频工具 |
| Fluent 2 [Layout](https://fluent2.microsoft.design/layout) / [Motion](https://fluent2.microsoft.design/motion) | 以空间关系、层级、响应式内容重排表达结构；桌面工作区及多面板；以物体关联解释变换 | 大屏把卡片无目的拉宽；每层独立移动制造视觉混乱 |
| Linear [A design reset](https://linear.app/now/a-design-reset) / [UI redesign II](https://linear.app/now/how-we-redesigned-the-linear-ui) | 整体体验面临结构债务时重设布局骨架；在代表状态上用原型试信息密度和操作可达 | 把 Linear 深色视觉复制成通用美观模板；只局部换色不解决结构 |
| Stripe [Payment Element](https://docs.stripe.com/payments/mobile/embedded) | 同一业务可用不同选择布局，字段随已选方式出现；交易状态和核心数据可见。参考表单、结账、渐进配置 | 删除关键校验、用动画掩盖金额或等待、擅自改业务机制 |
| Vercel [Geist Typography](https://vercel.com/geist/typography) | 角色化字阶/字体参数协同，工程工具与高密度信息通用；使用等宽数值提高对齐 | 统一使用过小字号、把所有标题套成品牌大字 |
| Awwwards [Resn/VanMoof launch case](https://assets.awwwards.com/awards/gallery/2020/10/resn-vanmoof.pdf#page=5) | 叙事型品牌体验用媒体、关键场景和展示主角，不妨用高表现型空间互动；适合活动、品牌、商品展示 | 以获奖网站的重媒体与强滚动替换生产工具；没有降级就引入重特效 |
| Mobbin [Mobile flows](https://mobbin.com/explore/mobile/flows) / [Web flows](https://mobbin.com/explore/web/flows) | 按实际任务研究已发布界面流程，不仅对照一张截图。适用于导航、照片、批量、表单等交互 | 照抄截图或仅看第一屏；限制访问时不得绕开、不要强装 MCP |

## 动效与实现（依赖按现有技术栈）

| 来源 | 可借鉴的用途 | 注意 |
|---|---|---|
| Motion [Layout animations](https://motion.dev/docs/layout-animations) / [React transitions](https://motion.dev/docs/react-transitions) | 布局差值、共享元素、弹簧和手势已有工具 | 文字/圆角缩放变形与参数不通用，简单 CSS 足够就不安装 |
| GSAP [Flip](https://gsap.com/docs/v3/Plugins/Flip/) | 复杂 DOM 结构切换、列表重排和时间线 | 先处理中断/滚动/窗口变化再验证；不新增依赖只为轻微反馈 |
| Rive [State Machine](https://rive.app/docs/editor/state-machine/state-machine) | 将输入状态驱动矢量交互，多阶段 blended motion | 不把播放状态当业务状态；需要资源时确认实际许可与运行时 |
| Emil Kowalski [公开动画设计文章](https://emilkowal.ski/ui/building-an-animation-course) | 按压及时反馈，依据使用频率、速度、缓动和性能挑选动作；交互形式检验手感 | 不抄付费课程、私有技能/动画，参数只是待验证起点 |
| MDN [ViewTransition](https://developer.mozilla.org/en-US/docs/Web/API/ViewTransition) | 根据实际支持启用跨状态原生过渡，具备跳过/完成的处理点 | 不能假设所有客户端都支持，直接切换必须保留功能 |

如需无障碍数字门槛，用 [W3C Target Size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum) 与 [Contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum)。视觉语言和动效矩阵在 [layout.md](layout.md)、[motion.md](motion.md)；不重复阅读整个索引。
