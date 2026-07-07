import { AppLayout } from '@/components/layout/AppLayout'
import { CommandMenuProvider } from '@/components/providers/CommandMenuProvider'
import { ConfirmProvider } from '@/components/providers/ConfirmProvider'
import { KeyboardShortcutsProvider } from '@/components/providers/KeyboardShortcutsProvider'
import { SidebarProvider } from '@/contexts/SidebarContext'

export function ProtectedShell() {
  return (
    <SidebarProvider>
      <ConfirmProvider>
        <CommandMenuProvider>
          <KeyboardShortcutsProvider>
            <AppLayout />
          </KeyboardShortcutsProvider>
        </CommandMenuProvider>
      </ConfirmProvider>
    </SidebarProvider>
  )
}
