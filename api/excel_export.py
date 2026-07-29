import json
from io import BytesIO

import xlsxwriter

from api.schemas import ConversationDto


def build_conversations_workbook(conversations: list[ConversationDto]) -> bytes:
    output = BytesIO()
    workbook = xlsxwriter.Workbook(
        output,
        {
            "in_memory": True,
            "remove_timezone": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
        },
    )

    header_format = workbook.add_format(
        {
            "bold": True,
            "font_color": "#FFE500",
            "bg_color": "#151515",
            "border": 1,
            "border_color": "#151515",
            "align": "center",
            "valign": "vcenter",
        }
    )
    date_format = workbook.add_format({"num_format": "yyyy-mm-dd hh:mm:ss"})
    wrapped_format = workbook.add_format({"text_wrap": True, "valign": "top"})

    conversations_sheet = workbook.add_worksheet("Conversations")
    conversation_headers = [
        "conversation_id",
        "status",
        "user_id",
        "external_user_id",
        "username",
        "created_at",
        "updated_at",
        "message_count",
    ]
    conversations_sheet.write_row(0, 0, conversation_headers, header_format)

    for row_index, conversation in enumerate(conversations, start=1):
        user = conversation.user
        conversations_sheet.write_row(
            row_index,
            0,
            [
                conversation.id,
                conversation.status.value,
                user.id if user else None,
                user.external_user_id if user else None,
                user.username if user else None,
            ],
        )
        conversations_sheet.write_datetime(
            row_index, 5, conversation.created_at, date_format
        )
        conversations_sheet.write_datetime(
            row_index, 6, conversation.updated_at, date_format
        )
        conversations_sheet.write_number(row_index, 7, len(conversation.messages))

    _finish_sheet(
        conversations_sheet,
        len(conversations),
        len(conversation_headers),
        [38, 20, 38, 24, 24, 21, 21, 15],
    )

    messages_sheet = workbook.add_worksheet("Messages")
    message_headers = [
        "message_id",
        "conversation_id",
        "conversation_status",
        "user_id",
        "external_user_id",
        "username",
        "role",
        "content",
        "route_id",
        "route_name",
        "rating",
        "handoff_requested",
        "handed_to_agent",
        "retrieved_documents",
        "action_result",
        "created_at",
    ]
    messages_sheet.write_row(0, 0, message_headers, header_format)

    message_row = 1
    for conversation in conversations:
        user = conversation.user

        for message in conversation.messages:
            rating = (
                "positive"
                if message.user_rating == 1
                else "negative"
                if message.user_rating == 0
                else None
            )
            retrieved_documents = [
                document.model_dump(mode="json")
                for document in message.retrieved_documents
            ]

            messages_sheet.write_row(
                message_row,
                0,
                [
                    message.id,
                    conversation.id,
                    conversation.status.value,
                    user.id if user else None,
                    user.external_user_id if user else None,
                    user.username if user else None,
                    message.role.value,
                ],
            )
            messages_sheet.write(message_row, 7, message.content, wrapped_format)
            messages_sheet.write_row(
                message_row,
                8,
                [
                    message.detected_route_id,
                    message.detected_route_name,
                    rating,
                    message.handoff_requested,
                    message.handed_to_agent,
                    json.dumps(retrieved_documents, ensure_ascii=False),
                    json.dumps(message.action_result, ensure_ascii=False)
                    if message.action_result is not None
                    else None,
                ],
            )
            messages_sheet.write_datetime(
                message_row, 15, message.created_at, date_format
            )
            message_row += 1

    _finish_sheet(
        messages_sheet,
        message_row - 1,
        len(message_headers),
        [38, 38, 20, 38, 24, 24, 12, 60, 22, 24, 12, 18, 16, 55, 55, 21],
    )

    workbook.close()
    return output.getvalue()


def _finish_sheet(worksheet, data_row_count: int, column_count: int, widths: list[int]):
    worksheet.freeze_panes(1, 0)
    worksheet.set_row(0, 24)

    for column_index, width in enumerate(widths):
        worksheet.set_column(column_index, column_index, width)

    if data_row_count:
        worksheet.autofilter(0, 0, data_row_count, column_count - 1)

