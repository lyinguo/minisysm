import { inject, type InjectionKey } from 'vue'
import { useRouter, type RouteLocationRaw, type Router } from 'vue-router'

export type ReturnHandler = () => unknown
export type DocumentNavigation = {
  (target: RouteLocationRaw, onReturn?: ReturnHandler): ReturnType<Router['push']>
  readonly inPlace: boolean
  readonly embedded: boolean
  readonly parentPath: string
  back: () => Promise<boolean>
}

export const documentNavigationKey: InjectionKey<DocumentNavigation> = Symbol('documentNavigation')
export const applicationRouterKey: InjectionKey<Router> = Symbol('applicationRouter')

/** In a standalone page without a workspace, keep the normal deep link. */
export function useDocumentNavigation(): DocumentNavigation {
  const navigation = inject(documentNavigationKey, null)
  if (navigation) return navigation
  const router = useRouter()
  return Object.assign((target: RouteLocationRaw) => router.push(target), {
    inPlace: false, embedded: false, parentPath: '', back: async () => false
  })
}
