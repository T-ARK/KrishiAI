import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export const SOIL_TYPES = [
  'Alluvial',
  'Black',
  'Red',
  'Laterite',
  'Loamy',
  'Sandy Loam',
  'Clay Loam',
  'Coastal Sandy',
  'Forest Loam',
]

export const IRRIGATION_TYPES = [
  'Rainfed',
  'Drip',
  'Sprinkler',
  'Canal',
  'Borewell',
  'Moderate',
  'Mixed',
]

export const COMMON_CROPS = [
  'Rice (Paddy)',
  'Wheat',
  'Black Pepper',
  'Coconut',
  'Banana',
  'Tomato',
  'Cotton',
  'Maize',
  'Groundnut',
  'Soybean',
  'Mustard',
  'Chickpea (Bengal Gram)',
  'Finger Millet (Ragi)',
  'Onion',
  'Sugarcane',
  'Moong (Green Gram)',
]

export const INDIAN_STATES: Record<string, string[]> = {
  'Andhra Pradesh': ['Guntur', 'Krishna', 'East Godavari', 'Anantapur'],
  Assam: ['Kamrup', 'Jorhat', 'Dibrugarh'],
  Bihar: ['Patna', 'Muzaffarpur', 'Gaya'],
  Gujarat: ['Anand', 'Rajkot', 'Surat', 'Junagadh'],
  Haryana: ['Karnal', 'Hisar', 'Kurukshetra'],
  Karnataka: ['Bengaluru Rural', 'Mysuru', 'Belagavi', 'Mandya'],
  Kerala: ['Wayanad', 'Idukki', 'Palakkad', 'Thrissur', 'Alappuzha'],
  'Madhya Pradesh': ['Indore', 'Bhopal', 'Jabalpur', 'Ujjain'],
  Maharashtra: ['Nashik', 'Pune', 'Nagpur', 'Kolhapur'],
  Odisha: ['Cuttack', 'Sambalpur', 'Puri'],
  Punjab: ['Ludhiana', 'Amritsar', 'Patiala', 'Bathinda'],
  Rajasthan: ['Jaipur', 'Sri Ganganagar', 'Kota'],
  'Tamil Nadu': ['Coimbatore', 'Thanjavur', 'Madurai', 'Erode'],
  Telangana: ['Warangal', 'Nizamabad', 'Khammam'],
  'Uttar Pradesh': ['Lucknow', 'Meerut', 'Varanasi', 'Agra'],
  'West Bengal': ['Bardhaman', 'Nadia', 'Hooghly'],
}

export function getGreetingKey(): 'goodMorning' | 'goodAfternoon' | 'goodEvening' {
  const hr = new Date().getHours()
  if (hr < 12) return 'goodMorning'
  if (hr < 17) return 'goodAfternoon'
  return 'goodEvening'
}
