# EVT-02 前端（合作资源与权益）

Vite + React + TypeScript，简体中文管理后台，数据全部走后端 API（契约见 `../docs/CONTRACT.md`）。

## 启动

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

后端地址默认 `http://localhost:8000`，可用环境变量覆盖：

```bash
VITE_API_BASE=http://localhost:8000 npm run dev
```

生产构建：`npm run build`（含 `tsc --noEmit` 类型检查），预览：`npm run preview`。

## 页面

| 路由 | 页面 |
|---|---|
| `/cooperations` | 合作列表（阶段筛选、新建合作/机构） |
| `/cooperations/:id` | 合作详情（阶段流转、拟合作内容、生成权益） |
| `/benefits` | 权益与交付验收（方向筛选、分次交付、验收/退回、取消） |
| `/followups` | 到期跟进（汇总卡片、逾期/即将到期） |
| `/agreements` | 年度协议与分期（约定/已分配/剩余、分配收回/转移、分期收款） |
| `/expenses` | 费用台账（按活动、按币种汇总、新增费用） |

顶部导航 + 活动选择器（活动列表走 `GET /stubs/events`，选择记在 localStorage）。
金额以「分」传输、页面格式化为元；金额为 `null`（无授权）时显示「无权限查看」。
后端 422 错误的中文 `detail.message` 直接展示在页面上。
