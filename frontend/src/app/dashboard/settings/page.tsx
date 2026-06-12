'use client';

import { Card, Button, Input } from '@/components/ui';

export default function SettingsPage() {
  return (
    <div className="max-w-2xl space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings</h1>
        <p className="text-sm text-slate-500 mt-1">Manage your account</p>
      </div>

      <Card>
        <h2 className="text-lg font-semibold text-slate-900 mb-4">Profile</h2>
        <div className="space-y-4">
          <Input label="Full Name" defaultValue="John Doe" />
          <Input label="Email" type="email" defaultValue="john@example.com" />
          <Button>Save Changes</Button>
        </div>
      </Card>

      <Card>
        <h2 className="text-lg font-semibold text-slate-900 mb-4">Plan</h2>
        <div className="flex items-center justify-between">
          <div>
            <p className="font-medium text-slate-900">Free Plan</p>
            <p className="text-sm text-slate-500">Basic PDF tools and limited AI credits</p>
          </div>
          <Button variant="secondary">Upgrade</Button>
        </div>
      </Card>
    </div>
  );
}
