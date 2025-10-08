export interface City{
    cityName: string
    latitude: number
    longitude: number
    id: number
}

export interface Cities{
    cities: City[]
}

export interface GraphQlCities{
    data: Cities
}


export interface City1{
    cityName: string
    latitude: number
    longitude: number
    id: number
}
export interface allCities{
    allCities: City1[]
}

export interface GraphQlallCities{
    data: allCities
}