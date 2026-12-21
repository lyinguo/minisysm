import { useHttp } from '@/plugins/http'
import type { SystemDTO, SystemJsonVO, SaveSystemRequest, SystemRespJsonVO } from './type'

const base = '/c1-systemparameters/sys'

export async function getSystemSettings(): Promise<SystemJsonVO> {
  return useHttp().get<SystemDTO[]>(base + '/get-msg')
}

export async function saveSystemSettings(configs: SaveSystemRequest): Promise<SystemRespJsonVO> {
  return useHttp().put<number>(base + '/put-msg', configs, {
    headers: { 'Content-Type': 'application/json' }
  })
}
