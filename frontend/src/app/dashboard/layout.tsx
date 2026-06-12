'use client';

import { ReactNode } from 'react';
import { DashboardLayout } from '@/components/layouts/DashboardLayout';
import { RouteGuard } from '@/components/RouteGuard';

export default function DashboardRootLayout({ children }: { children: ReactNode }) {
  return (
    <RouteGuard>
      <DashboardLayout>{children}</DashboardLayout>
    </RouteGuard>
  );
}
