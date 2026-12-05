import { createBrowserRouter, Navigate, Outlet, useLocation } from 'react-router-dom';
import { lazy, Suspense, useEffect, type ReactNode } from 'react';
import { ErrorBoundary } from '../components/ErrorBoundary';
import NotFoundPage from './NotFoundPage';
import ErrorPage from './ErrorPage';

// W4：路由级懒加载，每个页面一个 chunk，首屏只带壳。
const P_home = lazy(() => import('../pages/p-home'));
const P_solution = lazy(() => import('../pages/p-solution'));
const P_tech_adv = lazy(() => import('../pages/p-tech_adv'));
const P_pricing = lazy(() => import('../pages/p-pricing'));
const P_free_detect = lazy(() => import('../pages/p-free_detect'));
const P_smart_consult = lazy(() => import('../pages/p-smart_consult'));
const P_api_doc = lazy(() => import('../pages/p-api_doc'));
const P_enterprise_consult = lazy(() => import('../pages/p-enterprise_consult'));
const P_about_us = lazy(() => import('../pages/p-about_us'));
const P_login = lazy(() => import('../pages/p-login'));
const P_register = lazy(() => import('../pages/p-register'));
const P_forgot_password = lazy(() => import('../pages/p-forgot_password'));
const P_user_center = lazy(() => import('../pages/p-user_center'));
const P_api_manage = lazy(() => import('../pages/p-api_manage'));
const P_judicial_detect = lazy(() => import('../pages/p-judicial_detect'));
const P_report_detail = lazy(() => import('../pages/p-report_detail'));
const P_objection_handle = lazy(() => import('../pages/p-objection_handle'));
const P_verify = lazy(() => import('../pages/p-verify'));

function Loading() {
  return (
    <div className="dg-wrap py-24">
      <p className="dg-body">页面加载中…</p>
    </div>
  );
}

const page = (node: ReactNode) => (
  <Suspense fallback={<Loading />}>
    <ErrorBoundary>{node}</ErrorBoundary>
  </Suspense>
);

function Listener() {
  const location = useLocation();
  useEffect(() => {
    const pageId = 'P-' + location.pathname.replace('/', '').toUpperCase();
    if (typeof window === 'object' && window.parent && window.parent.postMessage) {
      window.parent.postMessage({
        type: 'chux-path-change',
        pageId,
        pathname: location.pathname,
        search: location.search,
      }, '*');
    }
  }, [location]);

  return <Outlet />;
}

const router = createBrowserRouter([
  {
    path: '/',
    element: <Listener />,
    children: [
      { path: '/', element: <Navigate to="/home" replace={true} /> },
      { path: '/home', element: page(<P_home />), errorElement: <ErrorPage /> },
      { path: '/solution', element: page(<P_solution />), errorElement: <ErrorPage /> },
      { path: '/tech-adv', element: page(<P_tech_adv />), errorElement: <ErrorPage /> },
      { path: '/pricing', element: page(<P_pricing />), errorElement: <ErrorPage /> },
      { path: '/free-detect', element: page(<P_free_detect />), errorElement: <ErrorPage /> },
      { path: '/smart-consult', element: page(<P_smart_consult />), errorElement: <ErrorPage /> },
      { path: '/api-doc', element: page(<P_api_doc />), errorElement: <ErrorPage /> },
      { path: '/enterprise-consult', element: page(<P_enterprise_consult />), errorElement: <ErrorPage /> },
      { path: '/about-us', element: page(<P_about_us />), errorElement: <ErrorPage /> },
      { path: '/login', element: page(<P_login />), errorElement: <ErrorPage /> },
      { path: '/register', element: page(<P_register />), errorElement: <ErrorPage /> },
      { path: '/forgot-password', element: page(<P_forgot_password />), errorElement: <ErrorPage /> },
      { path: '/user-center', element: page(<P_user_center />), errorElement: <ErrorPage /> },
      { path: '/api-manage', element: page(<P_api_manage />), errorElement: <ErrorPage /> },
      { path: '/judicial-detect', element: page(<P_judicial_detect />), errorElement: <ErrorPage /> },
      { path: '/report-detail', element: page(<P_report_detail />), errorElement: <ErrorPage /> },
      { path: '/objection-handle', element: page(<P_objection_handle />), errorElement: <ErrorPage /> },
      { path: '/verify', element: page(<P_verify />), errorElement: <ErrorPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export default router;