"""Versioned weights. Caller owns the transaction and locks the scope before authorization."""
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.db.models.weight_configs import WeightConfig


class WeightConfigsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def lock_global(self) -> bool:
        anchor = select(WeightConfig.weight_config_id).where(
            WeightConfig.weight_config_id == "wgt_01JQZ8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z8Z",
            WeightConfig.scope == "global", WeightConfig.version == 1,
        ).with_for_update()
        return await self.session.scalar(anchor) is not None

    async def current(self, class_id: str | None) -> WeightConfig | None:
        starts = func.coalesce(WeightConfig.effective_from, WeightConfig.created_at)
        return await self.session.scalar(
            select(WeightConfig).where(
                or_(WeightConfig.class_id == class_id, WeightConfig.scope == "global"),
                starts <= func.statement_timestamp(),
            ).order_by(
                WeightConfig.class_id.is_not(None).desc(), starts.desc(), WeightConfig.version.desc(),
            ).limit(1)
        )

    async def save_locked(
        self, class_id: str | None, actor_id: str, values: dict[str, float], effective_from: datetime | None,
    ) -> tuple[WeightConfig, bool, bool]:
        """Return the saved row, whether it was created, and whether it wins at read time."""
        latest = await self.session.scalar(
            select(WeightConfig).where(WeightConfig.class_id == class_id)
            .order_by(WeightConfig.version.desc()).limit(1).execution_options(populate_existing=True)
        )
        if latest is not None:
            if latest.config_json == values and latest.effective_from == effective_from:
                wins = await self.current(class_id) is latest
                if effective_from is not None or wins:
                    return latest, False, wins
            latest.is_active = False
            await self.session.flush()

        row = WeightConfig(
            weight_config_id=ClassesRepository.new_id("wgt_"),
            scope="global" if class_id is None else "class", class_id=class_id,
            config_json=values, version=1 if latest is None else latest.version + 1,
            effective_from=effective_from, created_by=actor_id, created_at=func.statement_timestamp(),
        )
        self.session.add(row)
        await self.session.flush()
        return row, True, await self.current(class_id) is row
