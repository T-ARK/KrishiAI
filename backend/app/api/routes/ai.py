"""Multilingual AI Farming Assistant routes."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.models.models import Conversation, Message, User
from app.schemas.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationDetailOut,
    ConversationOut,
    MessageOut,
)
from app.services.ai_assistant import run_ai_assistant
from app.services.plant_doctor import analyze_plant_image, validate_and_save_image
from app.services.supabase_rest import (
    is_supabase_user,
    sb_delete,
    sb_insert,
    sb_patch,
    sb_select,
    sb_select_one,
    sb_upload_plant_image,
    sb_user_context,
)

router = APIRouter(prefix="/api/ai", tags=["AI Farming Assistant"])


@router.post("/chat", response_model=ChatResponse)
@limiter.limit("20/minute")
async def chat_with_assistant(
    request: Request,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await _process_chat_turn(
        db=db,
        user=current_user,
        message_text=payload.message,
        conversation_id=payload.conversation_id,
        language=payload.language or current_user.preferred_language,
        crop_context=payload.crop_context,
        image_url=None,
    )


@router.post("/chat/with-image", response_model=ChatResponse)
@limiter.limit("15/minute")
async def chat_with_image_attachment(
    request: Request,
    message: str = Form(default="Please analyze this crop photograph and suggest next steps.", max_length=2000),
    conversation_id: Optional[int] = Form(default=None),
    language: Optional[str] = Form(default=None),
    crop_context: Optional[str] = Form(default=None),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw_bytes = await image.read()
    try:
        safe_name, image_url, pil_img = validate_and_save_image(
            raw_bytes, image.filename or "attachment.jpg", image.content_type
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    sb_token = None
    if is_supabase_user(current_user):
        sb_token, auth_uid, _ = sb_user_context(current_user)
        sb_url = sb_upload_plant_image(
            sb_token, auth_uid, safe_name, raw_bytes, image.content_type
        )
        if sb_url:
            image_url = sb_url

    lang = language or current_user.preferred_language
    cv_diagnosis = await analyze_plant_image(
        db=db,
        pil_img=pil_img,
        image_filename=safe_name,
        image_url=image_url,
        crop_name=(crop_context or "Crop Leaf").strip(),
        affected_part="Leaf",
        symptoms_text=message.strip(),
        language=lang,
        supabase_token=sb_token,
    )
    metrics = cv_diagnosis.get("visual_metrics") or {}
    visual_note = (
        f"[Visual screening finding: {cv_diagnosis.get('possible_condition')}; "
        f"green={metrics.get('green_chlorophyll_pct')}%, yellow={metrics.get('yellow_chlorosis_pct')}%, "
        f"brown_lesion={metrics.get('brown_lesion_pct')}%, white_surface={metrics.get('white_surface_pct')}%, "
        f"spots={metrics.get('detected_spot_clusters')}]"
    )
    return await _process_chat_turn(
        db=db,
        user=current_user,
        message_text=message,
        conversation_id=conversation_id,
        language=lang,
        crop_context=crop_context,
        image_url=image_url,
        extra_prompt_context=visual_note,
        cv_diagnosis=cv_diagnosis,
    )


async def _process_chat_turn(
    db: Session,
    user: User,
    message_text: str,
    conversation_id: Optional[int],
    language: str,
    crop_context: Optional[str],
    image_url: Optional[str],
    extra_prompt_context: str = "",
    cv_diagnosis: Optional[dict] = None,
) -> ChatResponse:
    if is_supabase_user(user):
        token, auth_uid, sb_uid = sb_user_context(user)
        if conversation_id is not None:
            conv = sb_select_one(
                "conversations",
                token,
                {"id": f"eq.{conversation_id}", "auth_user_id": f"eq.{auth_uid}"},
            )
            if not conv:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        else:
            title = message_text.strip()[:72] + ("..." if len(message_text.strip()) > 72 else "")
            conv = sb_insert(
                "conversations",
                token,
                {
                    "user_id": sb_uid,
                    "auth_user_id": auth_uid,
                    "title": title or "Farming Consultation",
                    "language": language,
                    "crop_context": crop_context,
                },
            )

        history_rows = sb_select(
            "messages",
            token,
            {"conversation_id": f"eq.{conv['id']}", "order": "created_at.asc"},
        )
        history = [{"role": m["role"], "content": m["content"]} for m in history_rows]

        user_msg = sb_insert(
            "messages",
            token,
            {
                "conversation_id": conv["id"],
                "auth_user_id": auth_uid,
                "role": "user",
                "content": message_text.strip(),
                "image_path": image_url,
                "language": language,
            },
        )

        question_for_ai = f"{message_text.strip()} {extra_prompt_context}".strip()
        structured, summary, ai_mode = await run_ai_assistant(
            db=db,
            user=user,
            question=question_for_ai,
            language=language,
            crop_hint=crop_context or conv.get("crop_context"),
            history=history,
            cv_diagnosis=cv_diagnosis,
        )

        assistant_msg = sb_insert(
            "messages",
            token,
            {
                "conversation_id": conv["id"],
                "auth_user_id": auth_uid,
                "role": "assistant",
                "content": summary,
                "structured_response": structured.model_dump(),
                "language": language,
            },
        )
        conv_updates: dict[str, object] = {
            "language": language,
            "updated_at": datetime.now(timezone.utc),
        }
        if structured.crop and not conv.get("crop_context"):
            conv_updates["crop_context"] = structured.crop
        sb_patch("conversations", token, {"id": f"eq.{conv['id']}"}, conv_updates)

        return ChatResponse(
            conversation_id=conv["id"],
            user_message=MessageOut.model_validate(user_msg),
            assistant_message=MessageOut.model_validate(assistant_msg),
            structured=structured,
            ai_mode=ai_mode,
            disclaimer="AI advisory is informational; consult your Krishi Vigyan Kendra (KVK) before high-risk chemical treatments.",
        )

    if conversation_id is not None:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.user_id == user.id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    else:
        title = message_text.strip()[:72] + ("..." if len(message_text.strip()) > 72 else "")
        conv = Conversation(
            user_id=user.id,
            title=title or "Farming Consultation",
            language=language,
            crop_context=crop_context,
        )
        db.add(conv)
        db.flush()

    history_rows = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in history_rows]

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=message_text.strip(),
        image_path=image_url,
        language=language,
    )
    db.add(user_msg)
    db.flush()

    question_for_ai = f"{message_text.strip()} {extra_prompt_context}".strip()
    structured, summary, ai_mode = await run_ai_assistant(
        db=db,
        user=user,
        question=question_for_ai,
        language=language,
        crop_hint=crop_context or conv.crop_context,
        history=history,
        cv_diagnosis=cv_diagnosis,
    )

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=summary,
        structured_response=structured.model_dump(),
        language=language,
    )
    db.add(assistant_msg)
    conv.language = language
    if structured.crop and not conv.crop_context:
        conv.crop_context = structured.crop
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        conversation_id=conv.id,
        user_message=MessageOut.model_validate(user_msg),
        assistant_message=MessageOut.model_validate(assistant_msg),
        structured=structured,
        ai_mode=ai_mode,
        disclaimer="AI advisory is informational; consult your Krishi Vigyan Kendra (KVK) before high-risk chemical treatments.",
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "conversations",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "updated_at.desc"},
        )
        return [ConversationOut.model_validate(r) for r in rows]

    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [ConversationOut.model_validate(r) for r in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        conv = sb_select_one(
            "conversations",
            token,
            {"id": f"eq.{conversation_id}", "auth_user_id": f"eq.{auth_uid}"},
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        msgs = sb_select(
            "messages",
            token,
            {"conversation_id": f"eq.{conversation_id}", "order": "created_at.asc"},
        )
        conv_data = dict(conv)
        conv_data["messages"] = msgs
        return ConversationDetailOut.model_validate(conv_data)

    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    return ConversationDetailOut.model_validate(conv)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        deleted = sb_delete(
            "conversations",
            token,
            {"id": f"eq.{conversation_id}", "auth_user_id": f"eq.{auth_uid}"},
        )
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        return None

    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return None
