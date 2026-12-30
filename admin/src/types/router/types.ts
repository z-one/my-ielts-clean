export interface AppRouteRecord {
  name?: string
  path: string
  hidden?: boolean
  alwaysShow?: boolean
  query?: string
  component?: string
  meta?: { title: string; icon?: string }
  children?: AppRouteRecord[]
}
