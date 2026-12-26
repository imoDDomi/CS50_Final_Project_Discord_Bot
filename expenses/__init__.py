# SPDX-License-Identifier: MIT
from redbot.core.utils import check_required_privileged_intents, get_end_user_data_statement

from .expenses import Expenses

__red_end_user_data_statement__ = get_end_user_data_statement(__file__)


async def setup(bot):
    check_required_privileged_intents(bot, __file__)
    await bot.add_cog(Expenses(bot))
