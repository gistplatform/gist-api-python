from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any, cast

from ._validation import DEFAULT_BASE_URL
from .resources.article_redirects import ArticleRedirects, AsyncArticleRedirects
from .resources.articles import Articles, AsyncArticles
from .resources.assets import Assets, AsyncAssets
from .resources.boards import AsyncBoards, Boards
from .resources.campaigns import AsyncCampaigns, Campaigns
from .resources.collections import AsyncCollections, Collections
from .resources.companies import AsyncCompanies, Companies
from .resources.company_properties import AsyncCompanyProperties, CompanyProperties
from .resources.contacts import AsyncContacts, Contacts
from .resources.conversations import AsyncConversations, Conversations
from .resources.deals import AsyncDeals, Deals
from .resources.ecommerce import AsyncEcommerce, Ecommerce
from .resources.events import AsyncEvents, Events
from .resources.forms import AsyncForms, Forms
from .resources.help_center import AsyncHelpCenter, HelpCenter
from .resources.idea_issues import AsyncIdeaIssues, IdeaIssues
from .resources.ideas import AsyncIdeas, Ideas
from .resources.insights import AsyncInsights, Insights
from .resources.news_centers import AsyncNewsCenters, NewsCenters
from .resources.news_items import AsyncNewsItems, NewsItems
from .resources.notes import AsyncNotes, Notes
from .resources.pipelines import AsyncPipelines, Pipelines
from .resources.posts import AsyncPosts, Posts
from .resources.roadmap import AsyncRoadmap, Roadmap
from .resources.segments import AsyncSegments, Segments
from .resources.stages import AsyncStages, Stages
from .resources.subscription_types import AsyncSubscriptionTypes, SubscriptionTypes
from .resources.tags import AsyncTags, Tags
from .resources.teammates import AsyncTeammates, Teammates
from .resources.teams import AsyncTeams, Teams
from .resources.ticket_states import AsyncTicketStates, TicketStates
from .resources.ticket_types import AsyncTicketTypes, TicketTypes
from .resources.tickets import AsyncTickets, Tickets
from .transport import AsyncTransport, Transport


class Client:
    """Synchronous client for the Gist REST API."""

    DEFAULT_BASE_URL = DEFAULT_BASE_URL

    def __init__(
        self,
        access_token: str,
        base_url: str = DEFAULT_BASE_URL,
        open_timeout: float = 5,
        read_timeout: float = 30,
        max_retries: int = 2,
        *,
        pause: Callable[[float], None] | None = None,
        clock: Callable[[], float] | None = None,
        uniform: Callable[[float, float], float] | None = None,
    ) -> None:
        self._transport = Transport(
            access_token=access_token,
            base_url=base_url,
            open_timeout=open_timeout,
            read_timeout=read_timeout,
            max_retries=max_retries,
            pause=pause,
            clock=clock,
            uniform=uniform,
        )
        self.teams = Teams(self._transport)
        self.news_items = NewsItems(self._transport)
        self.news_centers = NewsCenters(self._transport)
        self.collections = Collections(self._transport)
        self.help_center = HelpCenter(self._transport)
        self.article_redirects = ArticleRedirects(self._transport)
        self.ticket_types = TicketTypes(self._transport)
        self.ticket_states = TicketStates(self._transport)
        self.tickets = Tickets(self._transport)
        self.ideas = Ideas(self._transport)
        self.idea_issues = IdeaIssues(self._transport)
        self.boards = Boards(self._transport)
        self.roadmap = Roadmap(self._transport)
        self.posts = Posts(self._transport)
        self.insights = Insights(self._transport)
        self.assets = Assets(self._transport)
        self.articles = Articles(self._transport)
        self.conversations = Conversations(self._transport)
        self.contacts = Contacts(self._transport)
        self.ecommerce = Ecommerce(self._transport)
        self.teammates = Teammates(self._transport)
        self.subscription_types = SubscriptionTypes(self._transport)
        self.segments = Segments(self._transport)
        self.forms = Forms(self._transport)
        self.events = Events(self._transport)
        self.campaigns = Campaigns(self._transport)
        self.tags = Tags(self._transport)
        self.deals = Deals(self._transport)
        self.stages = Stages(self._transport)
        self.pipelines = Pipelines(self._transport)
        self.contact_notes = Notes(self._transport, "contacts")
        self.company_notes = Notes(self._transport, "companies")
        self.company_properties = CompanyProperties(self._transport)
        self.companies = Companies(self._transport)

    @property
    def base_url(self) -> str:
        return self._transport.base_url

    def __repr__(self) -> str:
        return f'<{type(self).__name__} base_url="{self.base_url}">'

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> Client:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def token_info(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._transport.request("GET", "/token/info", expect="workspace_id"),
        )


class AsyncClient:
    """Asynchronous client for the Gist REST API."""

    DEFAULT_BASE_URL = DEFAULT_BASE_URL

    def __init__(
        self,
        access_token: str,
        base_url: str = DEFAULT_BASE_URL,
        open_timeout: float = 5,
        read_timeout: float = 30,
        max_retries: int = 2,
        *,
        pause: Callable[[float], Awaitable[None]] | None = None,
        clock: Callable[[], float] | None = None,
        uniform: Callable[[float, float], float] | None = None,
    ) -> None:
        self._transport = AsyncTransport(
            access_token=access_token,
            base_url=base_url,
            open_timeout=open_timeout,
            read_timeout=read_timeout,
            max_retries=max_retries,
            pause=pause,
            clock=clock,
            uniform=uniform,
        )
        self.teams = AsyncTeams(self._transport)
        self.news_items = AsyncNewsItems(self._transport)
        self.news_centers = AsyncNewsCenters(self._transport)
        self.collections = AsyncCollections(self._transport)
        self.help_center = AsyncHelpCenter(self._transport)
        self.article_redirects = AsyncArticleRedirects(self._transport)
        self.ticket_types = AsyncTicketTypes(self._transport)
        self.ticket_states = AsyncTicketStates(self._transport)
        self.tickets = AsyncTickets(self._transport)
        self.ideas = AsyncIdeas(self._transport)
        self.idea_issues = AsyncIdeaIssues(self._transport)
        self.boards = AsyncBoards(self._transport)
        self.roadmap = AsyncRoadmap(self._transport)
        self.posts = AsyncPosts(self._transport)
        self.insights = AsyncInsights(self._transport)
        self.assets = AsyncAssets(self._transport)
        self.articles = AsyncArticles(self._transport)
        self.conversations = AsyncConversations(self._transport)
        self.contacts = AsyncContacts(self._transport)
        self.ecommerce = AsyncEcommerce(self._transport)
        self.teammates = AsyncTeammates(self._transport)
        self.subscription_types = AsyncSubscriptionTypes(self._transport)
        self.segments = AsyncSegments(self._transport)
        self.forms = AsyncForms(self._transport)
        self.events = AsyncEvents(self._transport)
        self.campaigns = AsyncCampaigns(self._transport)
        self.tags = AsyncTags(self._transport)
        self.deals = AsyncDeals(self._transport)
        self.stages = AsyncStages(self._transport)
        self.pipelines = AsyncPipelines(self._transport)
        self.contact_notes = AsyncNotes(self._transport, "contacts")
        self.company_notes = AsyncNotes(self._transport, "companies")
        self.company_properties = AsyncCompanyProperties(self._transport)
        self.companies = AsyncCompanies(self._transport)

    @property
    def base_url(self) -> str:
        return self._transport.base_url

    def __repr__(self) -> str:
        return f'<{type(self).__name__} base_url="{self.base_url}">'

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def __aenter__(self) -> AsyncClient:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    async def token_info(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._transport.request("GET", "/token/info", expect="workspace_id"),
        )
