import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api'
import { INDIAN_STATES } from '@/lib/utils'

type IndianLocationsResponse = {
  states: Record<string, string[]>
}

export function useIndianLocations() {
  const locationsQuery = useQuery({
    queryKey: ['indian-locations'],
    queryFn: () => api.get<IndianLocationsResponse>('/api/locations'),
    staleTime: 24 * 60 * 60 * 1000,
  })

  return locationsQuery.data?.states || INDIAN_STATES
}
