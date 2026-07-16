import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { Kbd } from '@/components/ui/kbd'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { useSidebar } from '@/contexts/SidebarContext'
import { useTheme } from '@/contexts/ThemeContext'
import { useAuth } from '@/contexts/AuthContext'

interface GoShortcut {
  key: string
  label: string
  url: string
  permission: string
}

const goShortcuts: GoShortcut[] = [
  { key: 'd', label: 'Dashboard', url: '/dashboard', permission: 'dashboard.view' },
  { key: 'm', label: 'Mapa', url: '/map', permission: 'map.view' },
  { key: 'p', label: 'Pipeline', url: '/crm/pipeline', permission: 'leads.view' },
  { key: 'r', label: 'Leads', url: '/crm/leads', permission: 'leads.view' },
  { key: 'a', label: 'Agenda', url: '/crm/agenda', permission: 'crm.agenda.view' },
  { key: 's', label: 'Negócios', url: '/sales', permission: 'workflow.sales.view' },
  { key: 't', label: 'Contratos', url: '/contracts', permission: 'contracts.view' },
  { key: 'e', label: 'Empreendimentos', url: '/developments', permission: 'developments.view' },
  { key: 'c', label: 'Clientes', url: '/clients', permission: 'clients.view' },
  { key: 'l', label: 'Lotes', url: '/lots', permission: 'lots.view' },
  { key: 'u', label: 'Utilizadores', url: '/users', permission: 'users.view' },
]

function isTypingTarget(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) return false
  const tag = target.tagName.toLowerCase()
  return tag === 'input' || tag === 'textarea' || tag === 'select' || target.isContentEditable
}

export function KeyboardShortcutsProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const { toggleCollapsed } = useSidebar()
  const { toggleTheme } = useTheme()
  const { hasPermission } = useAuth()
  const [helpOpen, setHelpOpen] = useState(false)
  const pendingGo = useRef(false)
  const goTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if (isTypingTarget(event.target)) return
      const key = event.key.toLowerCase()

      if ((event.metaKey || event.ctrlKey) && event.shiftKey && key === 'l') {
        event.preventDefault()
        toggleTheme()
        return
      }

      if ((event.metaKey || event.ctrlKey) && key === 'b') {
        event.preventDefault()
        toggleCollapsed()
        return
      }

      if (event.metaKey || event.ctrlKey || event.altKey) return

      if (key === '?') {
        event.preventDefault()
        setHelpOpen((prev) => !prev)
        return
      }

      if (pendingGo.current) {
        pendingGo.current = false
        clearTimeout(goTimer.current)
        const shortcut = goShortcuts.find((s) => s.key === key)
        if (shortcut && hasPermission(shortcut.permission)) {
          event.preventDefault()
          navigate(shortcut.url)
        }
        return
      }

      if (key === 'g') {
        pendingGo.current = true
        goTimer.current = setTimeout(() => {
          pendingGo.current = false
        }, 1200)
      }
    }

    document.addEventListener('keydown', handler)
    return () => {
      document.removeEventListener('keydown', handler)
      clearTimeout(goTimer.current)
    }
  }, [navigate, toggleCollapsed, toggleTheme, hasPermission])

  return (
    <>
      {children}
      <Dialog open={helpOpen} onOpenChange={setHelpOpen}>
        <DialogContent className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Atalhos de teclado</DialogTitle>
            <DialogDescription>Navegue pelo FGLC ERP com o teclado.</DialogDescription>
          </DialogHeader>
          <div className="space-y-2.5 text-sm">
            <ShortcutRow label="Abrir pesquisa global"><Kbd>⌘</Kbd><Kbd>K</Kbd></ShortcutRow>
            <ShortcutRow label="Recolher / expandir menu"><Kbd>⌘</Kbd><Kbd>B</Kbd></ShortcutRow>
            <ShortcutRow label="Alternar tema"><Kbd>⌘</Kbd><Kbd>⇧</Kbd><Kbd>L</Kbd></ShortcutRow>
            <ShortcutRow label="Mostrar esta ajuda"><Kbd>?</Kbd></ShortcutRow>
            <div className="my-3 h-px bg-border" />
            {goShortcuts.map((s) => (
              <ShortcutRow key={s.key} label={`Ir para ${s.label}`}>
                <Kbd>G</Kbd>
                <Kbd>{s.key.toUpperCase()}</Kbd>
              </ShortcutRow>
            ))}
          </div>
        </DialogContent>
      </Dialog>
    </>
  )
}

function ShortcutRow({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-muted-foreground">{label}</span>
      <span className="flex items-center gap-1">{children}</span>
    </div>
  )
}
