import { Link, NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { EventProvider, useEvent } from './components';
import Cooperations from './pages/Cooperations';
import CooperationDetail from './pages/CooperationDetail';
import Benefits from './pages/Benefits';
import Followups from './pages/Followups';
import Agreements from './pages/Agreements';
import Expenses from './pages/Expenses';

const NAV = [
  { to: '/cooperations', label: '合作列表' },
  { to: '/benefits', label: '权益与交付验收' },
  { to: '/followups', label: '到期跟进' },
  { to: '/agreements', label: '年度协议与分期' },
  { to: '/expenses', label: '费用台账' },
];

function Shell() {
  const { events, eventId, setEventId, eventsError, reloadEvents } = useEvent();
  const { pathname } = useLocation();
  const onDetail = /^\/cooperations\/.+/.test(pathname);
  return (
    <>
      <header className="topbar">
        <div className="brand">合作资源与权益<small>EVT-02</small></div>
        <nav className="nav">
          <NavLink to="/cooperations" end className={({ isActive }) => (isActive ? 'active' : '')}>
            合作列表
          </NavLink>
          <Link to="/cooperations" className={onDetail ? 'active' : ''} title="从合作列表点进某条合作查看详情">
            合作详情
          </Link>
          {NAV.slice(1).map((n) => (
            <NavLink key={n.to} to={n.to} className={({ isActive }) => (isActive ? 'active' : '')}>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="event-picker">
          <label htmlFor="event-select">当前活动</label>
          <select
            id="event-select"
            value={eventId}
            onChange={(e) => setEventId(e.target.value)}
          >
            <option value="">全部活动</option>
            {events.map((e) => (
              <option key={e.id} value={e.id}>{e.name}</option>
            ))}
          </select>
        </div>
      </header>
      {eventsError && (
        <div className="banner">
          <span>活动列表加载失败：{eventsError}</span>
          <button className="btn btn-sm btn-ghost" onClick={reloadEvents}>重试</button>
        </div>
      )}
      <main className="page">
        <Routes>
          <Route path="/" element={<Navigate to="/cooperations" replace />} />
          <Route path="/cooperations" element={<Cooperations />} />
          <Route path="/cooperations/:id" element={<CooperationDetail />} />
          <Route path="/benefits" element={<Benefits />} />
          <Route path="/followups" element={<Followups />} />
          <Route path="/agreements" element={<Agreements />} />
          <Route path="/expenses" element={<Expenses />} />
          <Route path="*" element={<Navigate to="/cooperations" replace />} />
        </Routes>
      </main>
    </>
  );
}

export default function App() {
  return (
    <EventProvider>
      <Shell />
    </EventProvider>
  );
}
