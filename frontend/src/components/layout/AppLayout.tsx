import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Navbar } from '@/components/layout/Navbar'
import { Sidebar } from '@/components/layout/Sidebar'
import { useSidebar } from '@/contexts/SidebarContext'
import { cn } from '@/lib/utils'

export function AppLayout() {
  const { collapsed, mobileOpen, setMobileOpen } = useSidebar()
  const location = useLocation()

  useEffect(() => {
    setMobileOpen(false)
  }, [location.pathname, setMobileOpen])

  useEffect(() => {
    document.body.style.overflow = mobileOpen ? 'hidden' : ''
    return () => {
      document.body.style.overflow = ''
    }
  }, [mobileOpen])

  return (
    <div className="min-h-screen bg-muted/30">
      <Sidebar />
      <div className={cn('flex min-h-screen flex-col transition-[padding] duration-300', collapsed ? 'lg:pl-[74px]' : 'lg:pl-64')}>
        <Navbar />
        <main className="flex-1 px-4 py-5 sm:px-6 sm:py-6 lg:px-8">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.2, ease: 'easeOut' }}
            className="mx-auto w-full max-w-[1500px]"
          >
            <Outlet />
          </motion.div>
        </main>
      </div>
    </div>
  )
}
