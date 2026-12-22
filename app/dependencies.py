from typing import Annotated

from fastapi import Depends, Request

from app.services.person_service import PersonService


def get_person_service(request: Request) -> PersonService:
    """Obtém a instância compartilhada do PersonService criada no lifespan da aplicação."""
    return request.app.state.person_service


PersonServiceDep = Annotated[PersonService, Depends(get_person_service)]
