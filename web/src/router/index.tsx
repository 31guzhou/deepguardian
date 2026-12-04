import { createBrowserRouter, Navigate, Outlet, useLocation } from 'react-router-dom';
import { useEffect } from 'react';
import { ErrorBoundary } from '../components/ErrorBoundary';

import P_home from '../pages/p-home';
import P_solution from '../pages/p-solution';
import P_tech_adv from '../pages/p-tech_adv';
import P_pricing from '../pages/p-pricing';
import P_free_detect from '../pages/p-free_detect';
import P_smart_consult from '../pages/p-smart_consult';
import P_api_doc from '../pages/p-api_doc';
import P_enterprise_consult from '../pages/p-enterprise_consult';
import P_about_us from '../pages/p-about_us';
import P_login from '../pages/p-login';
import P_register from '../pages/p-register';
import P_forgot_password from '../pages/p-forgot_password';
import P_user_center from '../pages/p-user_center';
import P_api_manage from '../pages/p-api_manage';
import P_judicial_detect from '../pages/p-judicial_detect';
import P_report_detail from '../pages/p-report_detail';
import P_objection_handle from '../pages/p-objection_handle';
import NotFoundPage from './NotFoundPage';
import ErrorPage from './ErrorPage';

function Listener() {
  const location = useLocation();
  useEffect(() => {
    const pageId = 'P-' + location.pathname.replace('/', '').toUpperCase();
    console.log('当前pageId:', pageId, ', pathname:', location.pathname, ', search:', location.search);
    if (typeof window === 'object' && window.parent && window.parent.postMessage) {
      window.parent.postMessage({
        type: 'chux-path-change',
        pageId: pageId,
        pathname: location.pathname,
        search: location.search,
      }, '*');
    }
  }, [location]);

  return <Outlet />;
}

// 使用 createBrowserRouter 创建路由实例
const router = createBrowserRouter([
  {
    path: '/',
    element: <Listener />,
    children: [
      {
        path: '/',
        element: <Navigate to='/home' replace={true} />,
      },
      {
        path: '/home',
        element: (
          <ErrorBoundary>
            <P_home />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/solution',
        element: (
          <ErrorBoundary>
            <P_solution />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/tech-adv',
        element: (
          <ErrorBoundary>
            <P_tech_adv />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/pricing',
        element: (
          <ErrorBoundary>
            <P_pricing />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/free-detect',
        element: (
          <ErrorBoundary>
            <P_free_detect />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/smart-consult',
        element: (
          <ErrorBoundary>
            <P_smart_consult />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/api-doc',
        element: (
          <ErrorBoundary>
            <P_api_doc />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/enterprise-consult',
        element: (
          <ErrorBoundary>
            <P_enterprise_consult />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/about-us',
        element: (
          <ErrorBoundary>
            <P_about_us />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/login',
        element: (
          <ErrorBoundary>
            <P_login />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/register',
        element: (
          <ErrorBoundary>
            <P_register />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/forgot-password',
        element: (
          <ErrorBoundary>
            <P_forgot_password />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/user-center',
        element: (
          <ErrorBoundary>
            <P_user_center />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/api-manage',
        element: (
          <ErrorBoundary>
            <P_api_manage />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/judicial-detect',
        element: (
          <ErrorBoundary>
            <P_judicial_detect />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/report-detail',
        element: (
          <ErrorBoundary>
            <P_report_detail />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '/objection-handle',
        element: (
          <ErrorBoundary>
            <P_objection_handle />
          </ErrorBoundary>
        ),
        errorElement: <ErrorPage />,
      },
      {
        path: '*',
        element: <NotFoundPage />,
      },
    ]
  }
]);

export default router;