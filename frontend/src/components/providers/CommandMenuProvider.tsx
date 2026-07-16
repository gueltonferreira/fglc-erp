import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { useNavigate } from 'react-router-dom'
import { Moon, Sun, LogOut, Plus } from 'lucide-react'
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
  CommandShortcut,
} from '@/components/ui/command'
import { navigation } from '@/config/navigation'
import { useAuth } from '@/contexts/AuthContext'
import { useTheme } from '@/contexts/ThemeContext'
import { PERMISSIONS } from '@/types/auth'

interface CommandMenuContextType {
  open: boolean
  setOpen: (value: boolean) => void
  toggle: () => void
}

const CommandMenuContext = createContext<CommandMenuContextType | undefined>(undefined)

const quickActions = [
  { title: 'Novo lead', url: '/crm/leads', permission: PERMISSIONS.LEADS_CREATE },
  { title: 'Pipeline comercial', url: '/crm/pipeline', permission: PERMISSIONS.LEADS_VIEW },
  { title: 'Novo cliente', url: '/clients', permission: PERMISSIONS.CLIENTS_CREATE },
  { title: 'Solicitar empreendimento', url: '/developments', permission: PERMISSIONS.DEVELOPMENTS_CREATE },
  { title: 'Novo lote', url: '/lots', permission: PERMISSIONS.LOTS_CREATE },
  { title: 'Novo utilizador', url: '/users', permission: PERMISSIONS.USERS_CREATE },
]

export function CommandMenuProvider({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const navigate = useNavigate()
  const { hasPermission, logout } = useAuth()
  const { toggleTheme, isDark } = useTheme()

  const toggle = useCallback(() => setOpen((prev) => !prev), [])

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpen((prev) => !prev)
      }
    }
    document.addEventListener('keydown', handler)
    return () => document.removeEventListener('keydown', handler)
  }, [])

  const runCommand = useCallback((command: () => void) => {
    setOpen(false)
    command()
  }, [])

  const value = useMemo(() => ({ open, setOpen, toggle }), [open, toggle])

  return (
    <CommandMenuContext.Provider value={value}>
      {children}
      <CommandDialog open={open} onOpenChange={setOpen}>
        <CommandInput placeholder="Pesquisar módulos, ações e comandos..." />
        <CommandList>
          <CommandEmpty>Nenhum resultado encontrado.</CommandEmpty>

          {navigation.map((group) => {
            const items = group.items.filter((item) => hasPermission(item.permission))
            if (items.length === 0) return null
            return (
              <CommandGroup key={group.label} heading={group.label}>
                {items.map((item) => (
                  <CommandItem
                    key={item.url}
                    value={`${item.title} ${item.keywords?.join(' ') ?? ''}`}
                    onSelect={() => runCommand(() => navigate(item.url))}
                  >
                    <item.icon />
                    {item.title}
                  </CommandItem>
                ))}
              </CommandGroup>
            )
          })}

          <CommandSeparator />

          <CommandGroup heading="Ações rápidas">
            {quickActions
              .filter((action) => hasPermission(action.permission))
              .map((action) => (
                <CommandItem
                  key={action.title}
                  value={action.title}
                  onSelect={() => runCommand(() => navigate(action.url))}
                >
                  <Plus />
                  {action.title}
                </CommandItem>
              ))}
          </CommandGroup>

          <CommandSeparator />

          <CommandGroup heading="Preferências">
            <CommandItem value="alternar tema" onSelect={() => runCommand(toggleTheme)}>
              {isDark ? <Sun /> : <Moon />}
              Alternar tema
              <CommandShortcut>⌘⇧L</CommandShortcut>
            </CommandItem>
            <CommandItem value="terminar sessao sair" onSelect={() => runCommand(() => logout())}>
              <LogOut />
              Terminar sessão
            </CommandItem>
          </CommandGroup>
        </CommandList>
      </CommandDialog>
    </CommandMenuContext.Provider>
  )
}

export function useCommandMenu() {
  const context = useContext(CommandMenuContext)
  if (context === undefined) {
    throw new Error('useCommandMenu must be used within a CommandMenuProvider')
  }
  return context
}
