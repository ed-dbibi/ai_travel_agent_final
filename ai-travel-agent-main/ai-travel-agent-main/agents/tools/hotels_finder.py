import os
from typing import Optional, List

import serpapi
from langchain.pydantic_v1 import BaseModel, Field
from langchain_core.tools import tool


class HotelsInput(BaseModel):
    q: str = Field(description='Location of the hotel')
    check_in_date: str = Field(description='Check-in date. Format: YYYY-MM-DD (e.g., 2024-06-22)')
    check_out_date: str = Field(description='Check-out date. Format: YYYY-MM-DD (e.g., 2024-06-28)')
    sort_by: Optional[str] = Field("8", description='Sorting parameter. Default is sort by highest rating')
    adults: Optional[int] = Field(1, description='Number of adults. Default is 1.')
    children: Optional[int] = Field(0, description='Number of children. Default is 0.')
    children_ages: Optional[List[int]] = Field(
        None,
        description='Ages of the children. Required if children > 0. Should match the number of children.'
    )
    rooms: Optional[int] = Field(1, description='Number of rooms. Default is 1.')
    hotel_class: Optional[str] = Field(
        None, description='Hotel class filter. Example values: "2", "3", "4"'
    )


class HotelsInputSchema(BaseModel):
    params: HotelsInput


@tool(args_schema=HotelsInputSchema)
def hotels_finder(params: HotelsInput):
    '''
    Find hotels using the Google Hotels engine via SerpAPI.

    Returns:
        dict: Top 5 hotel search results.
    '''

    if params.children and (not params.children_ages or len(params.children_ages) != params.children):
        raise ValueError("Number of `children_ages` must match `children` count if children > 0.")

    api_params = {
        'api_key': os.environ.get('SERPAPI_API_KEY'),
        'engine': 'google_hotels',
        'hl': 'en',
        'gl': 'us',
        'q': params.q,
        'check_in_date': params.check_in_date,
        'check_out_date': params.check_out_date,
        'currency': 'USD',
        'adults': params.adults,
        'children': params.children,
        'rooms': params.rooms,
        'sort_by': params.sort_by,
        'hotel_class': params.hotel_class
    }

    if params.children and params.children > 0:
        api_params['children_ages'] = params.children_ages

    search = serpapi.search(api_params)
    results = search.data

    return results.get('properties', [])[:5]
