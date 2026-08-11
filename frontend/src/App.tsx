import { createBrowserRouter, RouterProvider } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { DashboardPage } from './pages/DashboardPage';
import { StorePage } from './pages/StorePage';
import { ProductDetailPage } from './pages/ProductDetailPage';
import { ComparePage } from './pages/ComparePage';
import { WishlistPage } from './pages/WishlistPage';
import { OrdersPage } from './pages/OrdersPage';
import { WatchlistPage } from './pages/WatchlistPage';
import { SavedSearchesPage } from './pages/SavedSearchesPage';
import { DealsPage } from './pages/DealsPage';
import { GroupsPage } from './pages/GroupsPage';
import { CouponsPage } from './pages/CouponsPage';
import { AccountsPage } from './pages/AccountsPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { ErrorsPage } from './pages/ErrorsPage';
import { SettingsPage } from './pages/SettingsPage';
import { NotFoundPage } from './pages/NotFoundPage';

const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'store', element: <StorePage /> },
      { path: 'compare', element: <ComparePage /> },
      { path: 'wishlist', element: <WishlistPage /> },
      { path: 'orders', element: <OrdersPage /> },
      { path: 'watchlist', element: <WatchlistPage /> },
      { path: 'searches', element: <SavedSearchesPage /> },
      { path: 'deals', element: <DealsPage /> },
      { path: 'groups', element: <GroupsPage /> },
      { path: 'coupons', element: <CouponsPage /> },
      { path: 'accounts', element: <AccountsPage /> },
      { path: 'analytics', element: <AnalyticsPage /> },
      { path: 'errors', element: <ErrorsPage /> },
      { path: 'settings', element: <SettingsPage /> },
      { path: 'products/:platform/:id', element: <ProductDetailPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}
