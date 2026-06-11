import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  {
    path: '/',
    redirect: '/chat',
  },
  {
    path: '/chat',
    name: 'chat',
    component: () => import('../views/ChatView.vue'),
    meta: { title: '助手', icon: 'ChatDotRound' },
  },
  {
    path: '/dashboard',
    name: 'dashboard',
    component: () => import('../views/DashboardView.vue'),
    meta: { title: '控制台', icon: 'Odometer' },
  },
  {
    path: '/plants',
    name: 'plants',
    component: () => import('../views/PlantLibraryView.vue'),
    meta: { title: '植物库', icon: 'Collection' },
  },
  {
    path: '/calendar',
    name: 'calendar',
    component: () => import('../views/CalendarView.vue'),
    meta: { title: '日历', icon: 'Calendar' },
  },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

export default router
