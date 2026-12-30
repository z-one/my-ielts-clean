import type { AppRouteRecord } from '@/types/router/types'
export const resolveRouteTitle = (route: AppRouteRecord) => route.meta?.title || ''
