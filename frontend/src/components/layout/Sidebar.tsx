import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import { AnimatePresence, motion } from 'framer-motion'
import { ChevronDown, PanelLeftClose, X } from 'lucide-react'
import { Logo } from '@/components/common/Logo'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import { navigation, type NavChildItem, type NavItem } from '@/config/navigation'
import { useAuth } from '@/contexts/AuthContext'
import { useSidebar } from '@/contexts/SidebarContext'
import { cn } from '@/lib/utils'

export function Sidebar() {
  const { collapsed, toggleCollapsed, mobileOpen, setMobileOpen } = useSidebar()
  const { hasPermission } = useAuth()

  const visibleGroups = navigation
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => hasPermission(item.permission)),
    }))
    .filter((group) => group.items.length > 0)

  return (
    <>
      <AnimatePresence>
        {mobileOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setMobileOpen(false)}
            className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm lg:hidden"
          />
        )}
      </AnimatePresence>

      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 flex flex-col border-r border-sidebar-border bg-sidebar',
          'transition-[width,transform] duration-300 ease-in-out',
          'w-64 -translate-x-full lg:translate-x-0',
          collapsed ? 'lg:w-[74px]' : 'lg:w-64',
          mobileOpen && 'translate-x-0'
        )}
      >
        <div className={cn('flex h-16 items-center border-b border-sidebar-border px-4', collapsed && 'lg:justify-center lg:px-0')}>
          <Logo showText={!collapsed} size="sm" />
          <Button
            variant="ghost"
            size="icon"
            className="ml-auto lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Fechar menu"
          >
            <X className="h-5 w-5" />
          </Button>
        </div>

        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4 scrollbar-thin">
          {visibleGroups.map((group) => (
            <div key={group.label}>
              {!collapsed && (
                <p className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground/70">
                  {group.label}
                </p>
              )}
              <ul className="space-y-1">
                {group.items.map((item) => (
                  <li key={item.url}>
                    <SidebarNavItem item={item} collapsed={collapsed} onNavigate={() => setMobileOpen(false)} />
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        <div className="hidden border-t border-sidebar-border p-3 lg:block">
          <Button
            variant="ghost"
            size="sm"
            onClick={toggleCollapsed}
            className={cn('w-full justify-start gap-2 text-muted-foreground', collapsed && 'justify-center')}
          >
            <PanelLeftClose className={cn('h-4 w-4 transition-transform', collapsed && 'rotate-180')} />
            {!collapsed && <span>Recolher</span>}
          </Button>
        </div>
      </aside>
    </>
  )
}

function SidebarNavItem({
  item,
  collapsed,
  onNavigate,
}: {
  item: NavItem
  collapsed: boolean
  onNavigate: () => void
}) {
  const location = useLocation()
  const hasChildren = Boolean(item.children?.length)
  const childActive = hasChildren && item.children!.some((c: NavChildItem) => location.pathname === c.url)
  const [open, setOpen] = useState(location.pathname.startsWith(item.url) || childActive)

  const linkContent = (isActive: boolean) => (
    <>
      <item.icon className="h-[18px] w-[18px] shrink-0" />
      {!collapsed && <span className="truncate">{item.title}</span>}
      {!collapsed && hasChildren && (
        <ChevronDown
          className={cn('ml-auto h-4 w-4 transition-transform', open && 'rotate-180')}
          onClick={(e) => {
            e.preventDefault()
            e.stopPropagation()
            setOpen((prev: boolean) => !prev)
          }}
        />
      )}
      {isActive && (
        <motion.span
          layoutId="sidebar-active"
          className="absolute inset-y-1.5 left-0 w-1 rounded-r-full bg-primary"
        />
      )}
    </>
  )

  const baseClasses =
    'group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors'

  const link = (
    <NavLink
      to={item.url}
      end={item.url === '/dashboard'}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          baseClasses,
          collapsed && 'lg:justify-center lg:px-0',
          isActive
            ? 'bg-sidebar-accent text-sidebar-accent-foreground'
            : 'text-sidebar-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-accent-foreground'
        )
      }
    >
      {({ isActive }) => linkContent(isActive)}
    </NavLink>
  )

  return (
    <>
      {collapsed ? (
        <Tooltip>
          <TooltipTrigger asChild>{link}</TooltipTrigger>
          <TooltipContent side="right">{item.title}</TooltipContent>
        </Tooltip>
      ) : (
        link
      )}

      <AnimatePresence initial={false}>
        {hasChildren && open && !collapsed && (
          <motion.ul
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2 }}
            className="mt-1 space-y-1 overflow-hidden pl-4"
          >
            {item.children!.map((child: NavChildItem) => (
              <li key={child.url}>
                <NavLink
                  to={child.url}
                  onClick={onNavigate}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-3 rounded-lg border-l border-sidebar-border py-2 pl-4 pr-3 text-sm transition-colors',
                      isActive
                        ? 'font-medium text-primary'
                        : 'text-muted-foreground hover:text-foreground'
                    )
                  }
                >
                  <span className="h-1.5 w-1.5 rounded-full bg-current opacity-60" />
                  <span className="truncate">{child.title}</span>
                </NavLink>
              </li>
            ))}
          </motion.ul>
        )}
      </AnimatePresence>
    </>
  )
}
