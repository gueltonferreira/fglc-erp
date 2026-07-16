import { useNavigate } from 'react-router-dom'
import { Bell, LogOut, Menu, Search, Settings, User as UserIcon } from 'lucide-react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { Kbd } from '@/components/ui/kbd'
import { Breadcrumb } from '@/components/common/Breadcrumb'
import { QuickActions } from '@/components/common/QuickActions'
import { ThemeToggle } from '@/components/common/ThemeToggle'
import { useAuth } from '@/contexts/AuthContext'
import { useSidebar } from '@/contexts/SidebarContext'
import { useCommandMenu } from '@/components/providers/CommandMenuProvider'
import { useConfirm } from '@/components/providers/ConfirmProvider'
import { notify } from '@/lib/notify'
import { formatDateTime } from '@/lib/locale'
import { getInitials } from '@/lib/utils'
import { notificationsService } from '@/services/notifications'
import { PERMISSIONS, ROLE_LABELS } from '@/types/auth'

export function Navbar() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { toggleMobile, toggleCollapsed } = useSidebar()
  const { setOpen } = useCommandMenu()
  const { user, role, logout, hasPermission } = useAuth()
  const confirm = useConfirm()
  const canViewNotifications = hasPermission(PERMISSIONS.NOTIFICATIONS_VIEW)

  const { data: notifications } = useQuery({
    queryKey: ['notifications', 'navbar'],
    queryFn: () => notificationsService.list({ limit: 15 }),
    enabled: canViewNotifications,
    refetchInterval: 60_000,
  })

  const markReadMutation = useMutation({
    mutationFn: (id: string) => notificationsService.markRead(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['notifications'] })
    },
  })

  const items = notifications?.items ?? []
  const unreadCount = items.filter((n) => !n.is_read).length

  const handleLogout = async () => {
    const ok = await confirm({
      title: 'Terminar sessão?',
      description: 'Terá de iniciar sessão novamente para aceder ao FGLC ERP.',
      confirmText: 'Terminar sessão',
    })
    if (!ok) return
    await logout()
    notify.success('Sessão terminada')
    navigate('/login')
  }

  const openNotification = (id: string, entityType: string | null, entityId: string | null) => {
    if (!items.find((n) => n.id === id)?.is_read) {
      markReadMutation.mutate(id)
    }
    if (entityType === 'workflow_instance' && entityId) {
      navigate(`/sales/${entityId}`)
    }
  }

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b bg-background/80 px-4 backdrop-blur-md">
      <Button
        variant="ghost"
        size="icon"
        className="lg:hidden"
        onClick={toggleMobile}
        aria-label="Abrir menu"
      >
        <Menu className="h-5 w-5" />
      </Button>
      <Button
        variant="ghost"
        size="icon"
        className="hidden lg:inline-flex"
        onClick={toggleCollapsed}
        aria-label="Recolher menu"
      >
        <Menu className="h-5 w-5" />
      </Button>

      <div className="hidden min-w-0 md:block">
        <Breadcrumb />
      </div>

      <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
        <button
          onClick={() => setOpen(true)}
          className="hidden h-9 items-center gap-2 rounded-lg border bg-muted/40 px-3 text-sm text-muted-foreground transition-colors hover:bg-muted sm:flex"
        >
          <Search className="h-4 w-4" />
          <span>Pesquisar...</span>
          <Kbd className="ml-6">⌘K</Kbd>
        </button>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="ghost" size="icon" className="sm:hidden" onClick={() => setOpen(true)}>
              <Search className="h-5 w-5" />
            </Button>
          </TooltipTrigger>
          <TooltipContent>Pesquisar</TooltipContent>
        </Tooltip>

        <QuickActions />

        {canViewNotifications ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" aria-label="Notificações" className="relative">
                <Bell className="h-5 w-5" />
                {unreadCount > 0 ? (
                  <span className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-medium text-destructive-foreground">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                ) : null}
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-80">
              <DropdownMenuLabel>Notificações</DropdownMenuLabel>
              <DropdownMenuSeparator />
              {items.length === 0 ? (
                <div className="px-3 py-6 text-center text-sm text-muted-foreground">
                  Sem notificações no momento.
                </div>
              ) : (
                items.map((n) => (
                  <DropdownMenuItem
                    key={n.id}
                    className="flex cursor-pointer flex-col items-start gap-0.5 py-2"
                    onClick={() => openNotification(n.id, n.entity_type, n.entity_id)}
                  >
                    <span className={`text-sm ${n.is_read ? 'font-normal' : 'font-medium'}`}>
                      {n.title}
                    </span>
                    <span className="line-clamp-2 text-xs text-muted-foreground">{n.body}</span>
                    <span className="text-[10px] text-muted-foreground">
                      {formatDateTime(n.created_at)}
                    </span>
                  </DropdownMenuItem>
                ))
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null}

        <ThemeToggle />

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button className="flex items-center gap-2 rounded-full pl-1 outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <Avatar>
                <AvatarFallback>{getInitials(user?.full_name)}</AvatarFallback>
              </Avatar>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-60">
            <div className="flex items-center gap-3 px-2 py-2">
              <Avatar>
                <AvatarFallback>{getInitials(user?.full_name)}</AvatarFallback>
              </Avatar>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium">{user?.full_name}</p>
                <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
              </div>
            </div>
            {role && (
              <div className="px-2 pb-1.5">
                <Badge variant="success">{ROLE_LABELS[role]}</Badge>
              </div>
            )}
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => navigate('/profile')}>
              <UserIcon />
              Perfil
            </DropdownMenuItem>
            <DropdownMenuItem onClick={() => navigate('/change-password')}>
              <Settings />
              Alterar palavra-passe
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem
              onClick={handleLogout}
              className="text-destructive focus:bg-destructive/10 focus:text-destructive"
            >
              <LogOut />
              Terminar sessão
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  )
}
