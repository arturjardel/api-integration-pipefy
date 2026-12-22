"""Documentos GraphQL (queries e mutations) utilizados na integração com o Pipefy."""

PIPE_METADATA_QUERY = """
query GetPipeMetadata($pipeId: ID!) {
  pipe(id: $pipeId) {
    id
    name
    start_form_fields {
      id
      label
      type
      required
      options
      connected_repo {
        ... on Table {
          id
          name
        }
      }
    }
    phases {
      id
      name
      done
      cards_count
    }
  }
}
"""

TABLE_RECORDS_QUERY = """
query GetTableRecords($tableId: ID!, $after: String) {
  table_records(table_id: $tableId, first: 50, after: $after) {
    edges {
      node {
        id
        title
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

GET_CARD_QUERY = """
query GetCard($cardId: ID!) {
  card(id: $cardId) {
    id
    title
    url
    created_at
    pipe {
      id
    }
    current_phase {
      id
      name
      done
    }
    fields {
      field {
        id
        label
      }
      value
    }
  }
}
"""

LIST_CARDS_QUERY = """
query ListPipeCards($pipeId: ID!, $after: String) {
  allCards(pipeId: $pipeId, first: 50, after: $after) {
    edges {
      node {
        id
        title
        url
        created_at
        current_phase {
          id
          name
          done
        }
        fields {
          field {
            id
            label
          }
          value
        }
      }
    }
    pageInfo {
      hasNextPage
      endCursor
    }
  }
}
"""

CREATE_CARD_MUTATION = """
mutation CreateCard($pipeId: ID!, $title: String, $fields: [FieldValueInput]) {
  createCard(
    input: {
      pipe_id: $pipeId
      title: $title
      fields_attributes: $fields
    }
  ) {
    card {
      id
      title
      url
      created_at
      current_phase {
        id
        name
        done
      }
      fields {
        field {
          id
          label
        }
        value
      }
    }
  }
}
"""

MOVE_CARD_MUTATION = """
mutation MoveCardToPhase($cardId: ID!, $destinationPhaseId: ID!) {
  moveCardToPhase(
    input: {
      card_id: $cardId
      destination_phase_id: $destinationPhaseId
    }
  ) {
    card {
      id
      title
      url
      created_at
      current_phase {
        id
        name
        done
      }
      fields {
        field {
          id
          label
        }
        value
      }
    }
  }
}
"""

DELETE_CARD_MUTATION = """
mutation DeleteCard($cardId: ID!) {
  deleteCard(input: { id: $cardId }) {
    success
  }
}
"""
